from __future__ import annotations

import json

from .audit import record
from .db import connect


def get_claim(claim_id: str) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM claims WHERE claim_id = ?", (claim_id,)).fetchone()
    return dict(row) if row else None


def get_policy(policy_id: str) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM policies WHERE policy_id = ?", (policy_id,)).fetchone()
    return dict(row) if row else None


def get_payments(claim_id: str) -> list[dict]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM payments WHERE claim_id = ?", (claim_id,)).fetchall()
    return [dict(r) for r in rows]


def investigate(exception_id: str) -> dict:
    """Deterministic tool-using investigator.

    The agent may recommend hold, recover, or request_bank_trace. It may
    not pay, reverse, or close a claim. A human decision is required.
    """
    with connect() as conn:
        exc = conn.execute("SELECT * FROM exceptions WHERE id = ?", (exception_id,)).fetchone()
        if not exc:
            raise KeyError("exception not found")
        exc = dict(exc)

    evidence = []
    claim = get_claim(exc["claim_id"])
    evidence.append({"tool": "get_claim", "result": claim})
    policy = get_policy(claim["policy_id"]) if claim else None
    evidence.append({"tool": "get_policy", "result": policy})
    payments = get_payments(exc["claim_id"])
    evidence.append({"tool": "get_payments", "result": payments})

    kind = exc["kind"]
    if kind == "policy_inactive":
        recommendation = "hold"
        rationale = "Policy is not active. Do not pay. Route to underwriting."
    elif kind == "missing_payment":
        recommendation = "request_bank_trace"
        rationale = "Claim exists with no ledger payment. Ask treasury to trace. Do not reissue yet."
    elif kind == "amount_mismatch":
        paid = sum(p["amount_cents"] for p in payments)
        claimed = claim["amount_cents"] if claim else 0
        if paid > claimed:
            recommendation = "recover"
            rationale = f"Ledger paid ${paid / 100:,.2f} against claim ${claimed / 100:,.2f}. Recover the difference after human approval."
        else:
            recommendation = "hold"
            rationale = f"Ledger paid ${paid / 100:,.2f} against claim ${claimed / 100:,.2f}. Hold and reconcile before any top-up."
    elif kind == "orphan_payment":
        recommendation = "hold"
        rationale = "Payment has no claim. Hold funds movement and open a ClaimsCore search."
    elif kind == "missing_policy":
        recommendation = "hold"
        rationale = "Claim has no policy row. Do not pay until PolicyAdmin catches up."
    else:
        recommendation = "hold"
        rationale = "Unknown exception kind. Hold."

    with connect() as conn:
        conn.execute(
            "UPDATE exceptions SET recommendation = ?, rationale = ?, evidence_json = ? WHERE id = ?",
            (recommendation, rationale, json.dumps(evidence), exception_id),
        )
    record("agent", "investigate", "exception", exception_id, recommendation)
    return {
        "exception_id": exception_id,
        "recommendation": recommendation,
        "rationale": rationale,
        "evidence": evidence,
        "auto_pay": False,
    }


def decide(exception_id: str, actor: str, decision: str, notes: str) -> dict:
    if decision not in {"accept", "reject", "escalate"}:
        raise ValueError("decision must be accept, reject, or escalate")
    status = {"accept": "accepted", "reject": "rejected", "escalate": "escalated"}[decision]
    with connect() as conn:
        exc = conn.execute("SELECT * FROM exceptions WHERE id = ?", (exception_id,)).fetchone()
        if not exc:
            raise KeyError("exception not found")
        if not exc["recommendation"]:
            raise ValueError("investigate the exception before deciding")
        conn.execute(
            "INSERT INTO decisions (id, exception_id, actor, decision, notes, at) VALUES (?, ?, ?, ?, ?, datetime('now'))",
            (f"dc-{exception_id}-{actor}", exception_id, actor, decision, notes[:2000]),
        )
        conn.execute("UPDATE exceptions SET status = ? WHERE id = ?", (status, exception_id))
    record(actor, f"decide_{decision}", "exception", exception_id, notes[:500])
    return {"exception_id": exception_id, "status": status, "decision": decision}
