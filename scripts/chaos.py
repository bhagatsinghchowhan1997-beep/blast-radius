"""Game-day fault injection.

Usage: python scripts/chaos.py {processor-down|processor-timeout|bad-deploy|iam|throttle} [--restore]
"""
import argparse
import json

import boto3

NAME = "blast-radius"
FUNCTION, TABLE = f"{NAME}-api", f"{NAME}-payments"
ROLE, POLICY = f"{NAME}-lambda", f"{NAME}-table"


def processor(mode):
    def run(restore):
        # A data write, so it leaves no config change behind, like a real vendor outage.
        boto3.resource("dynamodb").Table(TABLE).put_item(
            Item={"pk": "chaos", "primary": "ok" if restore else mode})
    return run


def bad_deploy(restore):
    lam = boto3.client("lambda")
    env = lam.get_function_configuration(FunctionName=FUNCTION)["Environment"]["Variables"]
    env.pop("BUG", None)
    if not restore:
        env["BUG"] = "1"
    lam.update_function_configuration(FunctionName=FUNCTION, Environment={"Variables": env})


def iam(restore):
    client = boto3.client("iam")
    if not restore:
        client.delete_role_policy(RoleName=ROLE, PolicyName=POLICY)
        return
    arn = boto3.client("dynamodb").describe_table(TableName=TABLE)["Table"]["TableArn"]
    client.put_role_policy(RoleName=ROLE, PolicyName=POLICY, PolicyDocument=json.dumps({
        "Version": "2012-10-17",
        "Statement": [{"Effect": "Allow", "Resource": arn,
                       "Action": ["dynamodb:GetItem", "dynamodb:PutItem"]}],
    }))


def throttle(restore):
    lam = boto3.client("lambda")
    if restore:
        lam.delete_function_concurrency(FunctionName=FUNCTION)
    else:
        lam.put_function_concurrency(FunctionName=FUNCTION, ReservedConcurrentExecutions=0)


SCENARIOS = {"processor-down": processor("down"), "processor-timeout": processor("timeout"),
             "bad-deploy": bad_deploy, "iam": iam, "throttle": throttle}

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("scenario", choices=SCENARIOS)
    parser.add_argument("--restore", action="store_true")
    args = parser.parse_args()
    SCENARIOS[args.scenario](args.restore)
    print(f"{args.scenario}: {'restored' if args.restore else 'injected'}")
