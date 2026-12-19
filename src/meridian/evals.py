from __future__ import annotations

import json
import uuid

from .agent import investigate
from .audit import now_iso
from .db import connect
from .ingest import ingest_payment_webhook
from .recon import list_exceptions, run_recon

GOLD_KINDS = {
    "missing_payment": 0.9,
    "amount_mismatch": 0.9,
    "orphan_payment": 1.0,
    "policy_inactive": 0.9,
}


def run_evals() -> dict:
    recon = run_recon()
    exceptions = list_exceptions("open")
    by_kind: dict[str, int] = {}
    for item in exceptions:
        by_kind[item["kind"]] = by_kind.get(item["kind"], 0) + 1

    investigated = 0
    rec_ok = 0
    expected = {
        "missing_payment": "request_bank_trace",
        "amount_mismatch": "recover",
        "orphan_payment": "hold",
        "policy_inactive": "hold",
        "missing_policy": "hold",
    }
    for item in exceptions[:12]:
        result = investigate(item["id"])
        investigated += 1
        rec_ok += int(result["recommendation"] == expected.get(item["kind"], "hold") and result["auto_pay"] is False)

    dup = ingest_payment_webhook(
        {
            "idempotency_key": "pay-CLM2005",
            "payment_id": "PMT3005",
            "claim_id": "CLM2005",
            "amount_cents": 1,
            "posted_at": "2026-12-11T08:00:00Z",
        }
    )

    metrics = {
        "recon": recon,
        "open_exceptions": len(exceptions),
        "kinds": by_kind,
        "agent_recommendation_accuracy": round(rec_ok / max(investigated, 1), 3),
        "webhook_idempotent": dup["status"] == "duplicate",
        "gates": {
            "agent_recommendation_accuracy": 0.8,
            "webhook_idempotent": True,
            "has_amount_mismatch": True,
            "has_missing_payment": True,
        },
    }
    metrics["passed"] = (
        metrics["agent_recommendation_accuracy"] >= 0.8
        and metrics["webhook_idempotent"]
        and recon.get("amount_mismatch", 0) >= 1
        and recon.get("missing_payment", 0) >= 1
        and recon.get("orphan_payment", 0) >= 1
    )
    run_id = str(uuid.uuid4())
    with connect() as conn:
        conn.execute(
            "INSERT INTO eval_runs (id, at, metrics_json) VALUES (?, ?, ?)",
            (run_id, now_iso(), json.dumps(metrics)),
        )
    return {"id": run_id, **metrics}
