"""Payment authorisation service (demo, synthetic data only).

Safety rule: a payment that MAY have reached a processor is never sent again automatically.
"""
import hashlib
import json
import os
import time

import processors

table = None
MAX_FAILURES, OPEN_SECONDS = 5, 30
breakers = {}  # processor -> (consecutive failures, open until). Per Lambda instance.


def get_table():
    global table
    if table is None:
        import boto3
        table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
    return table


def log(level, **fields):
    print(json.dumps({"level": level, **fields}))


def emit_metrics(bad, started):
    print(json.dumps({
        "_aws": {"Timestamp": int(time.time() * 1000), "CloudWatchMetrics": [{
            "Namespace": "BlastRadius", "Dimensions": [["Service"]],
            "Metrics": [{"Name": "Requests", "Unit": "Count"}, {"Name": "Bad", "Unit": "Count"},
                        {"Name": "LatencyMs", "Unit": "Milliseconds"}]}]},
        "Service": "payments", "Requests": 1, "Bad": int(bad),
        "LatencyMs": (time.time() - started) * 1000,
    }))


def send(name, payment, down_mode):
    """Return (status, error_kind) for one payment."""
    failures, open_until = breakers.get(name, (0, 0))
    if time.time() < open_until:
        return "failed", "processor_unavailable"  # fail fast, nothing was sent
    for attempt in (1, 2):
        try:
            status = processors.authorise(payment, down_mode)
            breakers[name] = (0, 0)
            return status, None
        except processors.Unavailable:
            if attempt == 1:
                continue  # safe to retry: the request never left
            result = "failed", "processor_unavailable"
        except processors.Timeout:
            result = "unknown", "processor_timeout"  # money may have moved: do not retry
        break
    failures += 1
    breakers[name] = (failures, time.time() + OPEN_SECONDS if failures >= MAX_FAILURES else 0)
    return result


def claim(key, record):
    """Reserve an idempotency key. Return the existing record if it must not be processed again."""
    from botocore.exceptions import ClientError
    try:
        get_table().put_item(
            Item={"pk": key, **record},
            ConditionExpression="attribute_not_exists(pk) OR #s = :failed",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={":failed": "failed"},
        )
        return None
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
        return get_table().get_item(Key={"pk": key}, ConsistentRead=True)["Item"]


def authorise(event):
    headers = event.get("headers") or {}
    idem = headers.get("idempotency-key")
    try:
        body = json.loads(event.get("body") or "")
        amount, currency = int(body["amount"]), str(body["currency"])
    except (ValueError, KeyError, TypeError):
        return 400, {"error": "amount (minor units) and currency are required"}, None
    if not idem or amount <= 0:
        return 400, {"error": "Idempotency-Key header and a positive amount are required"}, None

    payment = {"amount": amount, "currency": currency}
    fingerprint = hashlib.sha256(f"{amount}:{currency}".encode()).hexdigest()
    key, sent = f"payment#{idem}", False
    try:
        if os.environ.get("BUG") == "1":
            raise ValueError("bad release: currency table missing")
        existing = claim(key, {"status": "pending", "fingerprint": fingerprint})
        if existing:
            if existing["fingerprint"] != fingerprint:
                return 409, {"error": "key already used for a different payment"}, None
            status = "unknown" if existing["status"] == "pending" else existing["status"]
            return 200, {"status": status, "replayed": True}, None

        route = get_table().get_item(Key={"pk": "routing"}).get("Item", {}).get("active", "primary")
        faults = get_table().get_item(Key={"pk": "chaos"}).get("Item", {})
        status, kind = send(route, payment, faults.get(route, "ok"))
        sent = status != "failed"
        get_table().put_item(Item={"pk": key, "status": status, "fingerprint": fingerprint,
                                   "processor": route, **payment})
    except Exception as exc:
        code = getattr(exc, "response", {}).get("Error", {}).get("Code", "")
        kind = "access_denied" if "AccessDenied" in code else "aws_error" if code else "app_error"
        status = "unknown" if sent else "failed"
        log("error", error_kind=kind, status=status, detail=code or str(exc), **payment)
        return 500, {"status": status}, status

    if kind:
        log("error", error_kind=kind, status=status, processor=route, **payment)
    return {"approved": 200, "declined": 200, "failed": 503, "unknown": 504}[status], \
        {"status": status, "processor": route}, status


def lambda_handler(event, context):
    started = time.time()
    code, body, status = authorise(event)
    if status:  # new payment attempts only; replays and bad requests do not count against the SLO
        emit_metrics(status in ("failed", "unknown"), started)
    return {"statusCode": code, "body": json.dumps(body)}
