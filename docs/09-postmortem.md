# Postmortem — duplicate BankLedger webhook

**Impact.** The same payment arrived twice during seed. Cash was counted once. Ingest log recorded a duplicate.

## What happened

BankLedger is at-least-once. The seed replays claim CLM2005's webhook. The second receipt hits the idempotency key and returns `duplicate`.

## Why this mattered

Without the key, recon would have treated the claim as an overpay and opened a false recover recommendation.

## Follow-up

Keep idempotency keys mandatory. Reject webhooks that omit them.
