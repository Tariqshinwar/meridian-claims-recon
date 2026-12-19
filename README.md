# Meridian claims recon and exception desk

Forward-deployed engagement case study: a regional insurer asked for an agent that would "close claims exceptions." The books did not agree. PolicyAdmin, ClaimsCore, and BankLedger each had a different amount, and payment webhooks arrived twice. Auto-pay would have been a control failure.

**This is a simulated customer engagement.** Meridian Mutual is fictional. All policies, claims, and payments are synthetic. The repo shows the delivery method: discovery, adapters for systems the customer already runs, idempotent ingest, reconciliation, a tool-using investigator that cannot move money, human decision, eval gates, and handoff.

## Why this is an FDE project

The hard part was not the agent prompt. It was:

- ClaimsCore returning 429 on the first page
- BankLedger webhooks that are at-least-once
- Nightly PolicyAdmin CSV with lapsed policies still attached to open claims
- An exception queue the night desk can work without a spreadsheet
- A rule that no recommendation pays a claim

## Run locally

Python 3.11+.

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
$env:PYTHONPATH = "$PWD\src"
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m uvicorn meridian.main:app --host 127.0.0.1 --port 8090
```

Open [http://127.0.0.1:8090](http://127.0.0.1:8090).

Docker:

```powershell
docker compose up --build
```

## Demo path

1. Open Exceptions. You should see missing payments, amount mismatches, an orphan payment, and inactive policies.
2. Open one row. Investigate. The agent calls claim, policy, and payment tools and writes a recommendation.
3. Try to accept before investigating on a fresh exception. The API rejects it.
4. Accept, reject, or escalate. The desk still cannot pay.
5. Ingest log shows the ClaimsCore 429 retry and the duplicate webhook.
6. Evals. Gates cover agent recommendations, webhook idempotency, and seeded breaks.

## Engagement file

| Document | What it is |
| --- | --- |
| [docs/01-discovery.md](docs/01-discovery.md) | What finance asked for vs what the night desk was doing |
| [docs/02-sow.md](docs/02-sow.md) | Scope, out of scope, success metrics |
| [docs/03-architecture.md](docs/03-architecture.md) | Adapters, recon, and the no-pay rule |
| [docs/04-runbook.md](docs/04-runbook.md) | How the night desk operates the system |
| [docs/05-eval-report.md](docs/05-eval-report.md) | Quality gates and failure analysis |
| [docs/06-executive-readout.md](docs/06-executive-readout.md) | One-page readout for finance leadership |
| [docs/07-field-notes.md](docs/07-field-notes.md) | What should become product vs stay custom |
| [docs/08-go-live.md](docs/08-go-live.md) | Cutover checklist |
| [docs/09-postmortem.md](docs/09-postmortem.md) | Duplicate webhook during the pilot build |
| [docs/SECURITY.md](docs/SECURITY.md) | Controls and limits |

## Stack

FastAPI, SQLite, simulated ClaimsCore, webhook ingest, pytest, Docker.

The investigator is deterministic on purpose. A model can sit behind the same tools later. The control that matters is that investigation and payment stay separate.
