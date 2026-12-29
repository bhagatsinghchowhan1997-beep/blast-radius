"""Gather evidence from CloudWatch (or Observe) and CloudTrail and print a verdict.

Usage: python -m agent.collect [--minutes 15] [--source observe] [--raise-alert] [--rca]
"""
import argparse
import json
from datetime import datetime, timedelta, timezone

import boto3

from agent import incidentio, observe, rca
from agent.verdict import CHANGE_WINDOW, Evidence, decide

NAME = "blast-radius"


def read_errors(start):
    events, first = [], None
    pages = boto3.client("logs").get_paginator("filter_log_events").paginate(
        logGroupName=f"/aws/lambda/{NAME}-api",
        startTime=int(start.timestamp() * 1000),
        filterPattern='{ $.level = "error" }',
    )
    for page in pages:
        for item in page["events"]:
            events.append(json.loads(item["message"]))
            when = datetime.fromtimestamp(item["timestamp"] / 1000, timezone.utc)
            first = min(first or when, when)
    return events, first


def read_throttles(start, end):
    points = boto3.client("cloudwatch").get_metric_statistics(
        Namespace="AWS/Lambda", MetricName="Throttles",
        Dimensions=[{"Name": "FunctionName", "Value": f"{NAME}-api"}],
        StartTime=start, EndTime=end, Period=60, Statistics=["Sum"],
    )["Datapoints"]
    hits = [p for p in points if p["Sum"] > 0]
    return int(sum(p["Sum"] for p in hits)), min((p["Timestamp"] for p in hits), default=None)


def read_changes(start):
    changes = set()
    # IAM is a global service: its CloudTrail events are recorded in us-east-1.
    for region in {boto3.session.Session().region_name, "us-east-1"}:
        pages = boto3.client("cloudtrail", region_name=region).get_paginator("lookup_events").paginate(
            LookupAttributes=[{"AttributeKey": "ReadOnly", "AttributeValue": "false"}],
            StartTime=start,
        )
        for page in pages:
            for event in page["Events"]:
                if event.get("EventSource") in ("lambda.amazonaws.com", "iam.amazonaws.com") \
                        and NAME in event.get("CloudTrailEvent", ""):
                    changes.add((event["EventTime"].astimezone(timezone.utc), event["EventName"]))
    return sorted(changes)


def collect(minutes, source="cloudwatch"):
    end = datetime.now(timezone.utc)
    start = end - timedelta(minutes=minutes)
    reader = observe.read_errors if source == "observe" else read_errors
    events, first_error = reader(start)
    throttles, first_throttle = read_throttles(start, end)
    return Evidence(events=events, throttles=throttles,
                    changes=read_changes(start - CHANGE_WINDOW),
                    first_failure=min(filter(None, [first_error, first_throttle]), default=None))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--minutes", type=int, default=15)
    parser.add_argument("--source", choices=["cloudwatch", "observe"], default="cloudwatch")
    parser.add_argument("--raise-alert", action="store_true", help="send the verdict to incident.io")
    parser.add_argument("--rca", action="store_true", help="write the RCA v1 draft to rca_v1.md")
    args = parser.parse_args()
    evidence = collect(args.minutes, args.source)
    verdict = decide(evidence)
    print(f"VERDICT: {verdict.result}")
    for line in verdict.reasons:
        print(f"  why:    {line}")
    for line in verdict.impact:
        print(f"  impact: {line}")
    print(f"ACTION:  {verdict.action}")
    if args.raise_alert and incidentio.raise_alert(verdict):
        print("Alert sent to incident.io")
    if args.rca and rca.write_rca(evidence, verdict):
        print("Draft written to rca_v1.md")
