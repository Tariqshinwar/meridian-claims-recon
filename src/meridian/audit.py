from __future__ import annotations

from datetime import datetime, timezone

from .db import connect


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def record(actor: str, action: str, entity: str, entity_id: str, detail: str) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO audit_events (at, actor, action, entity, entity_id, detail) VALUES (?, ?, ?, ?, ?, ?)",
            (now_iso(), actor, action, entity, entity_id, detail[:2000]),
        )


def recent(limit: int = 80) -> list[dict]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM audit_events ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]
