# Architecture — pilot

## Decision

One FastAPI process. Three adapters. One recon job. One investigator. SQLite. The investigator recommends. A person decides. Nothing in this repo can pay.

## Flow

```
PolicyAdmin CSV ─┐
ClaimsCore API  ─┼─► canonical tables ─► recon ─► exceptions
BankLedger hook ─┘         │
                           └─► investigator tools ─► recommendation ─► human decision
```

## Adapter notes

- ClaimsCore simulator returns 429 once, then paginates. The adapter retries.
- Webhooks carry an idempotency key. A replay is logged as duplicate and ignored.
- Policy CSV upserts. Missing columns fail the batch.

## Recon kinds

- `missing_payment`
- `amount_mismatch`
- `orphan_payment`
- `policy_inactive`
- `missing_policy`

## Why a deterministic investigator

The night desk needed a recommendation they could replay in an audit. A model can sit behind the same tools later. The control is the tool boundary and the no-pay rule, not the prose.
