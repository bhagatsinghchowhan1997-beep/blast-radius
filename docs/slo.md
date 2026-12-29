# Service level objectives: payment authorisation

| SLI | Good event | SLO (30 days) |
|---|---|---|
| Availability | Payment gets a definitive answer: approved or declined | 99.5% |
| Latency | Payment answered within 1 second | 95% |

A decline is a correct business answer, so it counts as good. `failed`, `unknown` and throttled requests count as bad. Replays and invalid requests are excluded.

**Error budget:** 0.5% of payments. At a steady request rate that equals about 3.6 hours of total outage in 30 days.

| Alert | Burn rate | Windows | Response |
|---|---|---|---|
| Fast burn | 14.4x | 1h and 5m | Page |
| Slow burn | 6x | 6h and 30m | Page |

**Budget policy:** when the budget is used up, only reliability fixes are released.

## Known limits

- The latency alarm is a simple p95 threshold, not a burn-rate alert.
- Requests rejected by API Gateway before Lambda are not counted.
- With very little traffic, a few errors can trigger an alert.
