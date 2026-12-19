from meridian.db import init_db
from meridian.ingest import ingest_claims_from_core, ingest_payment_webhook, ingest_policies_csv
from meridian.seed import seed
from meridian.sim import reset


def setup_module() -> None:
    init_db()
    seed(force=True)


def test_claims_core_retries_429() -> None:
    reset(
        [
            {
                "claim_id": "CLM7777",
                "policy_id": "POL1001",
                "amount_cents": 1000,
                "status": "approved",
                "service_date": "2026-11-01",
                "source_updated_at": "2026-12-10T00:00:00Z",
            }
        ]
    )
    result = ingest_claims_from_core()
    assert result["retries"] >= 1
    assert result["pulled"] == 1


def test_duplicate_webhook_is_ignored() -> None:
    payload = {
        "idempotency_key": "dup-key-1",
        "payment_id": "PMTDUP1",
        "claim_id": "CLM2001",
        "amount_cents": 500,
        "posted_at": "2026-12-12T00:00:00Z",
    }
    first = ingest_payment_webhook(payload)
    second = ingest_payment_webhook(payload)
    assert first["status"] == "accepted"
    assert second["status"] == "duplicate"


def test_policy_csv_requires_columns() -> None:
    try:
        ingest_policies_csv("id,name\n1,x")
        raised = False
    except ValueError:
        raised = True
    assert raised
