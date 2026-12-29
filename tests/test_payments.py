import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from botocore.exceptions import ClientError

sys.path.insert(0, str(Path(__file__).parent.parent / "app"))
import handler  # noqa: E402

from agent.verdict import DEPENDENCY, HEALTHY, NOT_SURE, OUR_CHANGE, Evidence, decide  # noqa: E402


class FakeTable:
    def __init__(self):
        self.items = {}

    def put_item(self, Item, ConditionExpression=None, **_):
        old = self.items.get(Item["pk"])
        if ConditionExpression and old and old["status"] != "failed":
            raise ClientError({"Error": {"Code": "ConditionalCheckFailedException"}}, "PutItem")
        self.items[Item["pk"]] = Item

    def get_item(self, Key, **_):
        item = self.items.get(Key["pk"])
        return {"Item": item} if item else {}


@pytest.fixture
def table(monkeypatch):
    fake = FakeTable()
    monkeypatch.setattr(handler, "table", fake)
    monkeypatch.setattr(handler.processors.time, "sleep", lambda _: None)
    monkeypatch.setattr(handler.processors.random, "random", lambda: 0.5)
    handler.breakers.clear()
    return fake


def pay(key="k1", amount=1000):
    response = handler.lambda_handler({
        "headers": {"idempotency-key": key},
        "body": json.dumps({"amount": amount, "currency": "AED"})}, None)
    return response["statusCode"], json.loads(response["body"])


def test_same_key_is_not_charged_twice(table, monkeypatch):
    calls = []
    monkeypatch.setattr(handler.processors, "authorise", lambda *a: calls.append(a) or "approved")
    pay()
    assert pay()[1] == {"status": "approved", "replayed": True}
    assert len(calls) == 1


def test_same_key_different_amount_is_rejected(table):
    pay()
    assert pay(amount=2000)[0] == 409


def test_timeout_is_unknown_and_never_resent(table):
    table.items["chaos"] = {"primary": "timeout"}
    assert pay()[0] == 504
    table.items["chaos"] = {"primary": "ok"}
    assert pay()[1] == {"status": "unknown", "replayed": True}


def test_failed_payment_can_be_retried_after_failover(table):
    table.items["chaos"] = {"primary": "down"}
    assert pay()[0] == 503
    table.items["routing"] = {"active": "backup"}
    assert pay()[1] == {"status": "approved", "processor": "backup"}


def test_circuit_breaker_stops_calling_a_dead_processor(table, monkeypatch):
    calls = []

    def down(*_):
        calls.append(1)
        raise handler.processors.Unavailable()

    monkeypatch.setattr(handler.processors, "authorise", down)
    for n in range(8):
        pay(key=str(n))
    assert len(calls) == 10  # 5 payments x 2 attempts, then fail fast


T = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
CHANGE = [(T - timedelta(minutes=3), "UpdateFunctionConfiguration")]


def event(kind, status="failed"):
    return {"error_kind": kind, "status": status, "amount": 1050, "currency": "AED"}


def test_verdicts():
    assert decide(Evidence()).result == HEALTHY
    assert decide(Evidence([event("app_error")], changes=CHANGE, first_failure=T)).result == OUR_CHANGE
    assert decide(Evidence([event("processor_unavailable")], first_failure=T)).result == DEPENDENCY
    assert decide(Evidence([event("processor_timeout")], changes=CHANGE,
                           first_failure=T)).result == NOT_SURE


def test_unknown_payments_are_counted_and_protected():
    verdict = decide(Evidence([event("processor_timeout", "unknown")] * 2, first_failure=T))
    assert verdict.impact == ["2 payments unknown (AED 21.00)"]
    assert "Do NOT resend" in verdict.action
