"""Show verdicts on synthetic evidence. No AWS, Observe or incident.io account needed."""
from datetime import datetime, timedelta, timezone

from agent.incidentio import build_event
from agent.verdict import Evidence, decide

NOW = datetime.now(timezone.utc)


def errors(kind, status, count):
    return [{"error_kind": kind, "status": status, "amount": 25000, "currency": "AED"}] * count


SCENARIOS = {
    "Bad release": Evidence(errors("app_error", "failed", 40), first_failure=NOW,
                            changes=[(NOW - timedelta(minutes=4), "UpdateFunctionConfiguration")]),
    "Processor timing out": Evidence(errors("processor_timeout", "unknown", 12), first_failure=NOW),
    "Conflicting evidence": Evidence(errors("processor_unavailable", "failed", 9), first_failure=NOW,
                                     changes=[(NOW - timedelta(minutes=2), "UpdateFunctionCode")]),
}

if __name__ == "__main__":
    for name, evidence in SCENARIOS.items():
        event = build_event(decide(evidence))
        print(f"=== {name}\n{event['title']}\n{event['description']}\n")
