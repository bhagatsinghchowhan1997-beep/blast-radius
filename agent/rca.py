"""Draft RCA v1 from the same evidence as the verdict. A person writes RCA v2."""
from datetime import datetime, timezone

from agent.verdict import HEALTHY, Evidence, Verdict


def draft_rca(ev: Evidence, verdict: Verdict, now=None):
    now = now or datetime.now(timezone.utc)
    timeline = [(when, f"Change: {name}") for when, name in ev.changes]
    if ev.first_failure:
        timeline.append((ev.first_failure, "First failure seen"))
    timeline.append((now, f"Verdict: {verdict.result}"))
    lines = [
        "# RCA v1 (machine draft, not reviewed)",
        "",
        f"**Hypothesis:** {verdict.result}",
        "",
        "## Evidence",
        *[f"- {r}" for r in verdict.reasons],
        "",
        "## Payment impact in the window checked",
        *([f"- {i}" for i in verdict.impact] or ["- none measured"]),
        "",
        "## Timeline (UTC)",
        *[f"- {when:%Y-%m-%d %H:%M:%S} {what}" for when, what in sorted(timeline)],
        "",
        "## Suggested action (needs human approval)",
        verdict.action,
        "",
        "## RCA v2 (to be completed by a person)",
        "- Confirmed root cause:",
        "- Was the v1 hypothesis right? (yes / partly / no):",
        "- What v1 missed or got wrong:",
        "- Actions, owners, due dates:",
    ]
    return "\n".join(lines) + "\n"


def write_rca(ev, verdict, path="rca_v1.md"):
    """Write the draft. A healthy verdict writes nothing."""
    if verdict.result == HEALTHY:
        return False
    with open(path, "w") as f:
        f.write(draft_rca(ev, verdict))
    return True
