"""Human-approved processor failover. Usage: python scripts/failover.py {primary|backup}"""
import argparse

import boto3

parser = argparse.ArgumentParser()
parser.add_argument("target", choices=["primary", "backup"])
target = parser.parse_args().target

print(f"This sends all NEW payments to the {target} processor.")
print("It does not resend any 'unknown' payment.")
if input(f"Type '{target}' to approve: ").strip() != target:
    raise SystemExit("Cancelled")
boto3.resource("dynamodb").Table("blast-radius-payments").put_item(
    Item={"pk": "routing", "active": target})
print(f"Routing is now: {target}")
