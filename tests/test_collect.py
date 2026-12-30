"""End to end through collect.py, with AWS replaced by canned responses."""
import json
from datetime import datetime, timedelta, timezone

from agent import collect
from agent.rca import draft_rca
from agent.verdict import OUR_CHANGE, decide


class FakeAWS:
    def __init__(self, service, now):
        self.service, self.now = service, now

    def get_paginator(self, operation):
        self.operation = operation
        return self

    def paginate(self, **_):
        if self.operation == "filter_log_events":
            message = {"level": "error", "error_kind": "app_error", "status": "failed",
                       "amount": 5000, "currency": "AED"}
            stamp = int((self.now - timedelta(minutes=2)).timestamp() * 1000)
            return [{"events": [{"message": json.dumps(message), "timestamp": stamp}]}]
        return [{"Events": [
            {"EventSource": "lambda.amazonaws.com", "EventName": "UpdateFunctionConfiguration",
             "EventTime": self.now - timedelta(minutes=5), "CloudTrailEvent": '"blast-radius-api"'},
            {"EventSource": "lambda.amazonaws.com", "EventName": "UpdateSomeoneElse",
             "EventTime": self.now - timedelta(minutes=5), "CloudTrailEvent": '"other-app"'},
        ]}]

    def get_metric_statistics(self, **_):
        return {"Datapoints": []}


def test_collect_to_rca(monkeypatch):
    now = datetime.now(timezone.utc)
    monkeypatch.setattr(collect.boto3, "client", lambda service, **_: FakeAWS(service, now))
    evidence = collect.collect(15)
    verdict = decide(evidence)
    assert verdict.result == OUR_CHANGE
    text = draft_rca(evidence, verdict)
    assert "UpdateFunctionConfiguration" in text and "UpdateSomeoneElse" not in text
    assert "1 payments failed (AED 50.00)" in text