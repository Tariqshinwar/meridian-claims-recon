from __future__ import annotations

import csv
import io
import time

from .audit import now_iso, record
from .db import connect
from .sim import fetch_claims_page


def log_ingest(source: str, external_id: str, result: str, detail: str) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO ingest_log (source, external_id, result, detail, at) VALUES (?, ?, ?, ?, ?)",
            (source, external_id, result, detail[:1000], now_iso()),
        )


def ingest_policies_csv(text: str) -> dict:
    reader = csv.DictReader(io.StringIO(text))
    required = {"policy_id", "member_name", "status", "premium_cents"}
    if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
        raise ValueError("policy CSV missing required columns")
    count = 0
    with connect() as conn:
        for row in reader:
            policy_id = (row.get("policy_id") or "").strip()
            if not policy_id:
                continue
            conn.execute(
                """
                INSERT INTO policies (policy_id, member_name, status, premium_cents)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(policy_id) DO UPDATE SET
                    member_name = excluded.member_name,
                    status = excluded.status,
                    premium_cents = excluded.premium_cents
                """,
                (
                    policy_id[:40],
                    (row.get("member_name") or "").replace("\x00", "").strip()[:120],
                    (row.get("status") or "").strip()[:20],
                    int(row.get("premium_cents") or 0),
                ),
            )
            count += 1
    log_ingest("policy_admin", "csv", "ok", f"upserted {count}")
    record("ingest", "policies_csv", "policy", "batch", f"{count} rows")
    return {"upserted": count}


def ingest_claims_from_core(max_retries: int = 4) -> dict:
    cursor = 0
    pulled = 0
    retries = 0
    while True:
        page = fetch_claims_page(cursor=cursor, limit=10)
        if page["status"] == 429:
            retries += 1
            log_ingest("claims_core", f"cursor-{cursor}", "retry", "429")
            if retries > max_retries:
                raise RuntimeError("ClaimsCore rate limit not cleared")
            time.sleep(page.get("retry_after") or 0)
            continue
        with connect() as conn:
            for item in page["items"]:
                conn.execute(
                    """
                    INSERT INTO claims (claim_id, policy_id, amount_cents, status, service_date, source_updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(claim_id) DO UPDATE SET
                        policy_id = excluded.policy_id,
                        amount_cents = excluded.amount_cents,
                        status = excluded.status,
                        service_date = excluded.service_date,
                        source_updated_at = excluded.source_updated_at
                    """,
                    (
                        item["claim_id"],
                        item["policy_id"],
                        int(item["amount_cents"]),
                        item["status"],
                        item["service_date"],
                        item["source_updated_at"],
                    ),
                )
                pulled += 1
        if page["next_cursor"] is None:
            break
        cursor = page["next_cursor"]
    log_ingest("claims_core", "full", "ok", f"pulled {pulled} retries {retries}")
    record("ingest", "claims_core", "claim", "batch", f"{pulled} claims, {retries} retries")
    return {"pulled": pulled, "retries": retries}


def ingest_payment_webhook(payload: dict) -> dict:
    key = (payload.get("idempotency_key") or "").strip()
    payment_id = (payload.get("payment_id") or "").strip()
    claim_id = (payload.get("claim_id") or "").strip()
    if not key or not payment_id or not claim_id:
        raise ValueError("payment webhook missing idempotency_key, payment_id, or claim_id")
    with connect() as conn:
        seen = conn.execute(
            "SELECT idempotency_key FROM webhook_receipts WHERE idempotency_key = ?",
            (key,),
        ).fetchone()
        if seen:
            log_ingest("bank_ledger", key, "duplicate", payment_id)
            return {"status": "duplicate", "idempotency_key": key}
        conn.execute(
            "INSERT INTO webhook_receipts (idempotency_key, received_at) VALUES (?, ?)",
            (key, now_iso()),
        )
        conn.execute(
            """
            INSERT INTO payments (payment_id, claim_id, amount_cents, posted_at, idempotency_key)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(payment_id) DO UPDATE SET
                claim_id = excluded.claim_id,
                amount_cents = excluded.amount_cents,
                posted_at = excluded.posted_at
            """,
            (
                payment_id[:40],
                claim_id[:40],
                int(payload.get("amount_cents") or 0),
                (payload.get("posted_at") or now_iso())[:40],
                key[:80],
            ),
        )
    log_ingest("bank_ledger", key, "ok", payment_id)
    record("ingest", "payment_webhook", "payment", payment_id, claim_id)
    return {"status": "accepted", "payment_id": payment_id}
