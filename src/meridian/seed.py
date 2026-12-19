from __future__ import annotations

from .db import connect, init_db
from .ingest import ingest_claims_from_core, ingest_payment_webhook, ingest_policies_csv
from .recon import run_recon
from .sim import reset

MEMBERS = [
    "Amina Rahman", "David Okoye", "Priya Patel", "Luis Nguyen", "Hannah Brooks",
    "Omar Haddad", "Grace Singh", "Noah Keller", "Leila Alvarez", "Samuel Berg",
]


def _policy_csv() -> str:
    lines = ["policy_id,member_name,status,premium_cents"]
    for i in range(1, 25):
        status = "lapsed" if i in {7, 19} else "active"
        lines.append(f"POL{1000+i},{MEMBERS[i % len(MEMBERS)]},{status},{12000 + i * 50}")
    return "\n".join(lines)


def _claims() -> list[dict]:
    claims = []
    for i in range(1, 37):
        policy_n = ((i - 1) % 24) + 1
        amount = 45000 + i * 175
        claims.append(
            {
                "claim_id": f"CLM{2000+i}",
                "policy_id": f"POL{1000+policy_n}",
                "amount_cents": amount,
                "status": "approved",
                "service_date": f"2026-11-{(i % 27) + 1:02d}",
                "source_updated_at": f"2026-12-10T0{i % 9}:00:00Z",
            }
        )
    return claims


def seed(force: bool = False) -> None:
    init_db()
    with connect() as conn:
        existing = conn.execute("SELECT COUNT(*) AS n FROM policies").fetchone()["n"]
        if existing and not force:
            return
        if force:
            for table in [
                "eval_runs", "audit_events", "decisions", "exceptions", "ingest_log",
                "webhook_receipts", "payments", "claims", "policies",
            ]:
                conn.execute(f"DELETE FROM {table}")

    ingest_policies_csv(_policy_csv())
    reset(_claims())
    ingest_claims_from_core()

    claims = _claims()
    for i, claim in enumerate(claims, start=1):
        if i % 8 == 0:
            continue  # missing payment
        amount = claim["amount_cents"]
        if i % 9 == 0:
            amount = amount + 2500  # overpay mismatch
        ingest_payment_webhook(
            {
                "idempotency_key": f"pay-{claim['claim_id']}",
                "payment_id": f"PMT{3000+i}",
                "claim_id": claim["claim_id"],
                "amount_cents": amount,
                "posted_at": "2026-12-11T08:00:00Z",
            }
        )
        if i == 5:
            ingest_payment_webhook(
                {
                    "idempotency_key": f"pay-{claim['claim_id']}",
                    "payment_id": f"PMT{3000+i}",
                    "claim_id": claim["claim_id"],
                    "amount_cents": amount,
                    "posted_at": "2026-12-11T08:00:00Z",
                }
            )

    ingest_payment_webhook(
        {
            "idempotency_key": "pay-orphan-1",
            "payment_id": "PMT9999",
            "claim_id": "CLM9999",
            "amount_cents": 88000,
            "posted_at": "2026-12-11T09:15:00Z",
        }
    )
    run_recon()
