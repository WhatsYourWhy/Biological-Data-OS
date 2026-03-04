# Service Level Objectives (SLOs)

## Scope
These objectives define error budgets and paging thresholds for critical ingest and semantic workflow reliability indicators.

## SLOs and alerts

| Objective | SLI definition | Target | Alert threshold | Window |
|---|---|---:|---:|---|
| Ingest durability | `ingest_durability_verified / ingest_total` | >= 99.9% | page if < 99.5% | rolling 7d |
| Parser stability | `parser_failures / ingest_total` | <= 0.5% | page if > 1.0% | rolling 1h |
| Canonical promotion quality | `canonical_rejections / ingest_total` | <= 1.0% | page if > 2.0% | rolling 4h |
| Ambiguity control | `ambiguity_rejections / semantic_total` | <= 5.0% | ticket if > 8.0%, page if > 12.0% | rolling 24h |
| Workflow timeout resilience | `workflow_timeouts / workflow_total` | <= 0.5% | page if > 1.0% | rolling 1h |
| Workflow retry pressure | `workflow_retries / workflow_total` | <= 2.0% | ticket if > 4.0% | rolling 24h |
| Agent escalation load | `agent_escalations / workflow_total` | <= 10.0% | ticket if > 15.0%, page if > 20.0% | rolling 24h |

## Operational notes
- Retry and timeout rates should be interpreted together: sustained retry growth without timeout growth can indicate transient upstream jitter.
- Escalation spikes should be correlated with ambiguity rate and canonical rejection rate before suppressing alerts.
- SLO breaches require linking to an incident runbook in `docs/runbooks/`.
