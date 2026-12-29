# Blast Radius

Incident triage for a payments service. It says whether the failure looks like **our change** or the **payment processor** (or that it is not sure), shows the **money at risk**, raises an incident.io alert and drafts **RCA v1** for a person to turn into RCA v2.

All data is synthetic and the processors are mocks.

## Try it without any accounts (Python 3.10+)

    python -m agent.demo

## Tests

    pip install -r requirements.txt
    python -m pytest -q

## Run on AWS (creates billable resources)

    cd terraform && terraform init && terraform apply
    cd .. && python scripts/traffic.py <API URL>
    python scripts/chaos.py bad-deploy
    python -m agent.collect --rca            # add --raise-alert and/or --source observe
    python scripts/chaos.py bad-deploy --restore

Run `terraform destroy` when finished. CloudTrail events can take several minutes to appear.

- incident.io: set `INCIDENTIO_ALERT_SOURCE_ID` and `INCIDENTIO_ALERT_TOKEN`.
- Observe: see the variables at the top of `agent/observe.py`.

See `docs/` for runbooks, SLOs and the postmortem template.

## Next

- Trigger RCA v1 from an incident.io webhook, so it is written while the incident is open.
- Score RCA v1 against RCA v2 across game days.
