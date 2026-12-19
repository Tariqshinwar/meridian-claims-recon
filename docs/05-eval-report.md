# Eval report

## Gates

| Gate | Threshold |
| --- | --- |
| Agent recommendation accuracy on the worked sample | 0.80 |
| Webhook replay is idempotent | required |
| Seeded amount mismatch present | required |
| Seeded missing payment present | required |
| Seeded orphan payment present | required |

## Failure analysis

- A claim can open more than one exception, for example inactive policy and missing payment. The desk works them as separate rows on purpose.
- Overpay mismatches recommend `recover`. Underpay would recommend `hold`. The seed uses overpay so the recover path is visible.
- Investigate is required before decide. That gate is a test, not a UI hint.

## Reproduce

```powershell
$env:PYTHONPATH = "$PWD\src"
python -m pytest -q
```
