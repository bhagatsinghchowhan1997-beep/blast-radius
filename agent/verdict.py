"""Turn evidence into a verdict. Pure logic, no AWS calls."""
from dataclasses import dataclass, field
from datetime import datetime, timedelta

OUR_CHANGE, DEPENDENCY = "our change", "payment processor failure"
NOT_SURE, HEALTHY = "not sure", "healthy"
CHANGE_WINDOW = timedelta(minutes=30)


@dataclass
class Evidence:
    events: list = field(default_factory=list)   # logged error dicts
    throttles: int = 0
    changes: list = field(default_factory=list)  # [(datetime, event_name)]
    first_failure: datetime | None = None


@dataclass
class Verdict:
    result: str
    reasons: list
    impact: list
    action: str


def money_at_risk(events):
    lines = []
    for status in ("failed", "unknown"):
        totals = {}
        for e in events:
            if e.get("status") == status:
                count, amount = totals.get(e["currency"], (0, 0))
                totals[e["currency"]] = count + 1, amount + e["amount"]
        lines += [f"{n} payments {status} ({cur} {amt / 100:,.2f})" for cur, (n, amt) in totals.items()]
    return lines


def decide(ev: Evidence) -> Verdict:
    external = sum(e["error_kind"].startswith("processor_") for e in ev.events)
    internal = len(ev.events) - external + ev.throttles
    impact = money_at_risk(ev.events)
    if ev.throttles:
        impact.append(f"{ev.throttles} requests throttled (amounts not known)")
    if not external and not internal:
        return Verdict(HEALTHY, ["No errors or throttles in the window"], [], "None")

    recent = [(when, name) for when, name in ev.changes
              if ev.first_failure and timedelta(0) <= ev.first_failure - when <= CHANGE_WINDOW]
    reasons = [f"{external} processor errors, {internal} internal errors or throttles"]
    reasons += [f"{name} at {when:%H:%M:%S} UTC, before the first failure" for when, name in recent]

    if internal > external and recent:
        result, action = OUR_CHANGE, f"Roll back {recent[-1][1]} (docs/runbooks.md)"
    elif external > internal and not recent:
        result, action = DEPENDENCY, "Fail over to the backup processor (docs/runbooks.md)"
    else:
        result, action = NOT_SURE, "Escalate to a human: evidence conflicts or is incomplete"
    if any(e.get("status") == "unknown" for e in ev.events):
        action += ". Do NOT resend 'unknown' payments until reconciled"
    return Verdict(result, reasons, impact, action)
