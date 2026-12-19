from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from .agent import decide, get_claim, get_payments, get_policy, investigate
from .audit import recent
from .db import connect, init_db
from .evals import run_evals
from .ingest import ingest_payment_webhook
from .recon import list_exceptions, run_recon
from .seed import seed

WEB = Path(__file__).resolve().parents[2] / "web"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    seed()
    yield


app = FastAPI(title="Meridian Claims Exception Desk", version="1.0.0", lifespan=lifespan)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; "
        "img-src 'self' data:; "
        "connect-src 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'"
    )
    return response


@app.exception_handler(Exception)
async def unhandled_error(_request: Request, exc: Exception) -> JSONResponse:
    if isinstance(exc, HTTPException):
        raise exc
    return JSONResponse({"detail": "request failed"}, status_code=500)


class PaymentIn(BaseModel):
    idempotency_key: str = Field(min_length=4, max_length=80)
    payment_id: str = Field(min_length=3, max_length=40)
    claim_id: str = Field(min_length=3, max_length=40)
    amount_cents: int = Field(ge=0, le=50_000_000)
    posted_at: str = Field(min_length=8, max_length=40)

    @field_validator("idempotency_key", "payment_id", "claim_id", "posted_at")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.replace("\x00", "").strip()


class DecisionIn(BaseModel):
    actor: str = Field(min_length=2, max_length=80)
    decision: str
    notes: str = Field(default="", max_length=2000)

    @field_validator("actor", "notes")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.replace("\x00", "").strip()


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "service": "meridian-claims-recon"}


@app.get("/api/metrics")
def metrics() -> dict:
    with connect() as conn:
        def count(sql: str) -> int:
            return conn.execute(sql).fetchone()[0]

        return {
            "policies": count("SELECT COUNT(*) FROM policies"),
            "claims": count("SELECT COUNT(*) FROM claims"),
            "payments": count("SELECT COUNT(*) FROM payments"),
            "open_exceptions": count("SELECT COUNT(*) FROM exceptions WHERE status = 'open'"),
            "accepted": count("SELECT COUNT(*) FROM exceptions WHERE status = 'accepted'"),
        }


@app.get("/api/exceptions")
def exceptions(status: str | None = "open") -> list[dict]:
    return list_exceptions(status)


@app.get("/api/exceptions/{exception_id}")
def get_exception(exception_id: str) -> dict:
    with connect() as conn:
        row = conn.execute("SELECT * FROM exceptions WHERE id = ?", (exception_id,)).fetchone()
        if not row:
            raise HTTPException(404, "exception not found")
        decisions = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM decisions WHERE exception_id = ? ORDER BY at", (exception_id,)
            )
        ]
    item = dict(row)
    import json

    item["evidence"] = json.loads(item.pop("evidence_json") or "[]")
    item["decisions"] = decisions
    claim = get_claim(item["claim_id"])
    item["claim"] = claim
    item["policy"] = get_policy(claim["policy_id"]) if claim else None
    item["payments"] = get_payments(item["claim_id"])
    return item


@app.get("/api/books")
def books() -> list[dict]:
    with connect() as conn:
        claims = [dict(r) for r in conn.execute("SELECT * FROM claims ORDER BY claim_id")]
        policies = {r["policy_id"]: dict(r) for r in conn.execute("SELECT * FROM policies")}
        payments = [dict(r) for r in conn.execute("SELECT * FROM payments")]
    pay_by_claim: dict[str, list[dict]] = {}
    for payment in payments:
        pay_by_claim.setdefault(payment["claim_id"], []).append(payment)
    rows = []
    for claim in claims:
        related = pay_by_claim.get(claim["claim_id"], [])
        paid = sum(p["amount_cents"] for p in related)
        policy = policies.get(claim["policy_id"])
        rows.append(
            {
                "claim_id": claim["claim_id"],
                "policy_id": claim["policy_id"],
                "member_name": policy["member_name"] if policy else None,
                "policy_status": policy["status"] if policy else "missing",
                "claim_cents": claim["amount_cents"],
                "paid_cents": paid,
                "payment_count": len(related),
                "service_date": claim["service_date"],
                "agrees": bool(policy and policy["status"] == "active" and related and paid == claim["amount_cents"]),
            }
        )
    return rows


@app.post("/api/exceptions/{exception_id}/investigate")
def investigate_exception(exception_id: str) -> dict:
    try:
        return investigate(exception_id)
    except KeyError:
        raise HTTPException(404, "exception not found")


@app.post("/api/exceptions/{exception_id}/decide")
def decide_exception(exception_id: str, body: DecisionIn) -> dict:
    try:
        return decide(exception_id, body.actor, body.decision, body.notes)
    except KeyError:
        raise HTTPException(404, "exception not found")
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.post("/api/recon/run")
def recon() -> dict:
    return run_recon()


@app.post("/api/webhooks/payments")
def payment_webhook(body: PaymentIn) -> dict:
    try:
        result = ingest_payment_webhook(body.model_dump())
        run_recon()
        return result
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.get("/api/ingest-log")
def ingest_log() -> list[dict]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM ingest_log ORDER BY id DESC LIMIT 80").fetchall()
    return [dict(r) for r in rows]


@app.get("/api/audit")
def audit() -> list[dict]:
    return recent()


@app.post("/api/evals/run")
def evals() -> dict:
    return run_evals()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB / "index.html")


app.mount("/static", StaticFiles(directory=WEB), name="static")
