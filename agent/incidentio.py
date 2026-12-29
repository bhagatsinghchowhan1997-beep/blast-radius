"""Raise the verdict in incident.io through an HTTP alert source.

Needs: INCIDENTIO_ALERT_SOURCE_ID and INCIDENTIO_ALERT_TOKEN (the source's secret).
An alert route in incident.io decides whether the alert opens an incident.
"""
import json
import os
import urllib.request

from agent.verdict import HEALTHY


def build_event(verdict):
    lines = [f"**Verdict:** {verdict.result}", "", "**Evidence**"]
    lines += [f"- {r}" for r in verdict.reasons]
    lines += ["", "**Payment impact**"]
    lines += [f"- {i}" for i in verdict.impact] or ["- none measured"]
    lines += ["", f"**Suggested action (human approval needed):** {verdict.action}",
              "", "Ask compliance whether this incident is reportable to your regulator."]
    return {
        "title": f"Payments: {verdict.result}",
        "status": "firing",
        "deduplication_key": "blast-radius:payments",  # repeat runs do not page again
        "description": "\n".join(lines),
        "metadata": {"service": "payments", "verdict": verdict.result},
    }


def raise_alert(verdict):
    """Send the alert. A healthy verdict sends nothing."""
    if verdict.result == HEALTHY:
        return False
    url = ("https://api.incident.io/v2/alert_events/http/"
           + os.environ["INCIDENTIO_ALERT_SOURCE_ID"])
    request = urllib.request.Request(url, data=json.dumps(build_event(verdict)).encode(), method="POST",
                                     headers={"Content-Type": "application/json",
                                              "Authorization": f"Bearer {os.environ['INCIDENTIO_ALERT_TOKEN']}"})
    with urllib.request.urlopen(request, timeout=20):
        return True
