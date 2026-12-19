from __future__ import annotations

import json
import uuid

from .audit import now_iso, record
from .db import connect


def _open_exception(conn, claim_id: str, kind: str, severity: str, detail: str) -> None:
    existing = conn.execute(
        "SELECT id FROM exceptions WHERE claim_id = ? AND kind = ? AND status = 'open'",
        (claim_id, kind),
    ).fetchone()
    if existing:
        conn.execute(
            "UPDATE exceptions SET detail = ?, severity = ? WHERE id = ?",
            (detail, severity, existing["id"]),
        )
        return
    conn.execute(
        """
        INSERT INTO exceptions (id, claim_id, kind, severity, detail, status, opened_at)
        VALUES (?, ?, ?, ?, ?, 'open', ?)
        """,
        (f"ex-{uuid.uuid4().hex[:10]}", claim_id, kind, severity, detail, now_iso()),
    )


def run_recon() -> dict:
    """Compare PolicyAdmin, ClaimsCore, and BankLedger.

    A claim is clean only when the policy is active, a payment exists, and
    the paid amount matches the claim amount. Everything else becomes an
    exception. The desk never auto-pays from this job.
    """
    counts = {
        "matched": 0,
        "amount_mismatch": 0,
        "missing_payment": 0,
        "orphan_payment": 0,
        "policy_inactive": 0,
        "missing_claim": 0,
    }
    with connect() as conn:
        claims = [dict(r) for r in conn.execute("SELECT * FROM claims").fetchall()]
        payments = [dict(r) for r in conn.execute("SELECT * FROM payments").fetchall()]
        policies = {r["policy_id"]: dict(r) for r in conn.execute("SELECT * FROM policies").fetchall()}
        pay_by_claim: dict[str, list[dict]] = {}
        for payment in payments:
            pay_by_claim.setdefault(payment["claim_id"], []).append(payment)

        claim_ids = {c["claim_id"] for c in claims}
        for claim in claims:
            policy = policies.get(claim["policy_id"])
            related = pay_by_claim.get(claim["claim_id"], [])
            paid = sum(p["amount_cents"] for p in related)
            if not policy:
                counts["missing_claim"] += 1
                _open_exception(conn, claim["claim_id"], "missing_policy", "high", "Claim has no PolicyAdmin row")
                continue
            if policy["status"] != "active":
                counts["policy_inactive"] += 1
                _open_exception(
                    conn,
                    claim["claim_id"],
                    "policy_inactive",
                    "high",
                    f"Policy {policy['policy_id']} is {policy['status']}",
                )
            if not related:
                counts["missing_payment"] += 1
                _open_exception(conn, claim["claim_id"], "missing_payment", "medium", "No BankLedger payment")
                continue
            if paid != claim["amount_cents"]:
                counts["amount_mismatch"] += 1
                _open_exception(
                    conn,
                    claim["claim_id"],
                    "amount_mismatch",
                    "high",
                    f"Claim ${claim['amount_cents'] / 100:,.2f} vs paid ${paid / 100:,.2f}",
                )
                continue
            if policy["status"] == "active":
                counts["matched"] += 1

        for payment in payments:
            if payment["claim_id"] not in claim_ids:
                counts["orphan_payment"] += 1
                _open_exception(
                    conn,
                    payment["claim_id"],
                    "orphan_payment",
                    "high",
                    f"Payment {payment['payment_id']} has no ClaimsCore row",
                )

    record("recon", "run", "book", "nightly", json.dumps(counts))
    return counts


def list_exceptions(status: str | None = "open") -> list[dict]:
    sql = "SELECT * FROM exceptions"
    args: tuple = ()
    if status:
        sql += " WHERE status = ?"
        args = (status,)
    sql += " ORDER BY opened_at"
    with connect() as conn:
        rows = [dict(r) for r in conn.execute(sql, args).fetchall()]
    for row in rows:
        row["evidence"] = json.loads(row.pop("evidence_json") or "[]")
    return rows
