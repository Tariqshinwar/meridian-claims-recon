# Statement of work — pilot

**Customer.** Meridian Mutual (simulated).

**Pilot window.** Four weeks on the night recon workstation.

## In scope

- PolicyAdmin CSV ingest
- ClaimsCore pull with retry on 429
- BankLedger webhook ingest with idempotency keys
- Nightly recon that types breaks
- Exception desk UI
- Tool-using investigator that cannot pay
- Human accept / reject / escalate
- Eval gates, audit log, runbook

## Out of scope

- Payment issuance or reversal
- Writeback to ClaimsCore
- Replacing treasury approval
- Multi-region HA

## Acceptance

The desk can load the seeded book, see typed exceptions, investigate one, and record a human decision. Eval gates pass. A replayed webhook does not double-count cash.
