# Runbook

## Start

```powershell
.\run.ps1
```

Health: `GET /api/health`. UI on port 8090.

## Night open

1. Confirm metrics: claims, payments, open exceptions.
2. Run recon if a late webhook arrived.
3. Work high severity first: amount mismatch, orphan payment, inactive policy.
4. Investigate before deciding.
5. Escalate anything that needs treasury.

## Duplicate webhook

Ingest log shows `duplicate`. Do not delete the original payment.

## Eval gate

Run Evals before promoting a change. `passed` must be true.

## Backup

Stop the service. Copy `data/meridian.db`.

## Incident

If a payment is double-counted, stop decisions, export audit and ingest logs, and compare webhook receipts to the payments table.
