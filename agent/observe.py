"""Read payment error events from Observe instead of CloudWatch Logs.

Needs: OBSERVE_CUSTOMER_ID, OBSERVE_TOKEN, OBSERVE_DATASET_ID, OBSERVE_PIPELINE.
OBSERVE_PIPELINE is OPAL over your ingested Lambda logs. It must return one row per
error with the columns in COLUMNS (ts_ms is the event time in epoch milliseconds).
"""
import json
import os
import urllib.request
from datetime import datetime, timezone

COLUMNS = ("ts_ms", "error_kind", "status", "amount", "currency")


def parse_rows(ndjson):
    events, first = [], None
    for line in ndjson.splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        missing = [c for c in COLUMNS if c not in row]
        if missing:
            raise ValueError(f"Observe result is missing columns: {', '.join(missing)}")
        events.append({"error_kind": row["error_kind"], "status": row["status"],
                       "amount": int(float(row["amount"])), "currency": row["currency"]})
        when = datetime.fromtimestamp(float(row["ts_ms"]) / 1000, timezone.utc)
        first = min(first or when, when)
    return events, first


def read_errors(start):
    customer = os.environ["OBSERVE_CUSTOMER_ID"]
    domain = os.environ.get("OBSERVE_DOMAIN", "observeinc.com")
    url = (f"https://{customer}.{domain}/v1/meta/export/query"
           f"?startTime={start:%Y-%m-%dT%H:%M:%SZ}&endTime={datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}")
    body = {"query": {"stages": [{
        "input": [{"inputName": "logs", "datasetId": os.environ["OBSERVE_DATASET_ID"]}],
        "stageID": "main",
        "pipeline": os.environ["OBSERVE_PIPELINE"],
    }]}}
    request = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST", headers={
        "Authorization": f"Bearer {customer} {os.environ['OBSERVE_TOKEN']}",
        "Content-Type": "application/json", "Accept": "application/x-ndjson"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return parse_rows(response.read().decode())
