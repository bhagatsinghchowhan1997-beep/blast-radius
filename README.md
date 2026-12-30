# Blast Radius

Incident triage for a payments service on AWS. When payments fail, it answers three questions: **was it our change or the payment processor** (or is it not sure), **how much money is at risk**, and **what should a person do next**. It sends the verdict to incident.io and Slack and drafts **RCA v1**, which a person reviews as RCA v2.

All payment data is synthetic and the processors are mocks.

## How it works

    API Gateway -> Lambda (mock payments) -> DynamoDB
                        |
          CloudWatch metrics and SLO burn alarms -> SNS -> incident.io -> Slack

    Agent (run by hand): CloudWatch Logs or Observe + CloudTrail
                         -> verdict, money impact, RCA v1 -> incident.io -> Slack

## Drill result (30 December 2026)

A bad configuration was injected on purpose, then 20 test payments were sent.

| Time (UTC) | Event |
|---|---|
| 08:44:34 | Configuration change |
| 08:44:50 | First failed payment |
| 08:45:47 | Fast-burn alarm |
| 08:50:08 | Agent verdict: our change (started by hand after a 5 minute wait) |

Impact measured: 20 payments failed, AED 20,119.58.

## Try it without any accounts (Python 3.10+)

    python -m agent.demo

## Tests

    pip install -r requirements.txt
    python -m pytest -q

## Run on AWS (creates billable resources)

    cd terraform && terraform init && terraform apply && cd ..
    URL=$(terraform -chdir=terraform output -raw url)
    python scripts/chaos.py bad-deploy
    python scripts/traffic.py "$URL" --count 20
    python -m agent.collect --minutes 30 --rca --raise-alert
    python scripts/chaos.py bad-deploy --restore

CloudTrail events can take several minutes to appear. Run `terraform -chdir=terraform destroy` when finished.

- incident.io verdicts: set `INCIDENTIO_ALERT_SOURCE_ID` and `INCIDENTIO_ALERT_TOKEN` (HTTP alert source).
- CloudWatch alarms in incident.io: subscribe the `blast-radius-alerts` SNS topic to a CloudWatch alert source.
- Observe (optional, not yet tried against a live account): see `agent/observe.py`.

See `docs/` for runbooks, SLOs and the postmortem template.

## Limits and next steps

- The agent does not yet start by itself when an alarm fires.
- RCA v1 does not yet include alarm times or the error message.
- The rules are simple and have been drilled on a small amount of traffic.
