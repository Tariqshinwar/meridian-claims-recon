from fastapi.testclient import TestClient

from meridian.db import init_db
from meridian.main import app
from meridian.seed import seed


def setup_module() -> None:
    init_db()
    seed(force=True)


client = TestClient(app)


def test_health() -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_exceptions_open() -> None:
    res = client.get("/api/exceptions")
    assert res.status_code == 200
    assert len(res.json()) >= 1


def test_eval_gates() -> None:
    res = client.post("/api/evals/run")
    assert res.status_code == 200
    body = res.json()
    assert body["passed"] is True
    assert body["webhook_idempotent"] is True


def test_books_and_exception_context() -> None:
    books = client.get("/api/books")
    assert books.status_code == 200
    assert len(books.json()) >= 30
    exceptions = client.get("/api/exceptions").json()
    detail = client.get(f"/api/exceptions/{exceptions[0]['id']}")
    assert detail.status_code == 200
    body = detail.json()
    assert "payments" in body
    assert "claim" in body


def test_security_headers() -> None:
    res = client.get("/api/health")
    assert res.headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in res.headers["content-security-policy"]
