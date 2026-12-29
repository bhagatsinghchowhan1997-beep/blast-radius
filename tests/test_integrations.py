import pytest

from agent import incidentio, observe
from agent.demo import SCENARIOS
from agent.verdict import DEPENDENCY, NOT_SURE, OUR_CHANGE, Evidence, decide


def test_demo_scenarios():
    assert [decide(e).result for e in SCENARIOS.values()] == [OUR_CHANGE, DEPENDENCY, NOT_SURE]


def test_alert_carries_the_resend_warning():
    event = incidentio.build_event(decide(SCENARIOS["Processor timing out"]))
    assert event["status"] == "firing"
    assert "Do NOT resend" in event["description"]


def test_healthy_verdict_sends_nothing():
    assert incidentio.raise_alert(decide(Evidence())) is False


def test_observe_rows():
    events, first = observe.parse_rows(
        '{"ts_ms": 1000, "error_kind": "app_error", "status": "failed", "amount": "500", "currency": "AED"}\n')
    assert events[0]["amount"] == 500 and first.timestamp() == 1


def test_observe_missing_column_fails_loudly():
    with pytest.raises(ValueError):
        observe.parse_rows('{"ts_ms": 1}')
