# Runbooks

Start every incident with `python -m agent.collect`.

## Payment processor failure
1. Confirm the errors are `processor_*` and there was no recent change.
2. `python scripts/failover.py backup`
3. Send test traffic and check that payments are approved.
4. Do not resend `unknown` payments. Reconcile each against the processor's records first.
5. When the primary recovers: `python scripts/failover.py primary`

## Our change
1. Identify the change named in the verdict.
2. Revert it (in a drill: `python scripts/chaos.py <scenario> --restore`).
3. Check the error rate falls.

## Not sure
Escalate. Do not fail over or roll back on a guess without saying so in the incident timeline.
