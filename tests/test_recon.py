from meridian.agent import decide, investigate
from meridian.db import connect, init_db
from meridian.recon import list_exceptions, run_recon
from meridian.seed import seed


def setup_module() -> None:
    init_db()
    seed(force=True)


def test_recon_finds_seeded_breaks() -> None:
    counts = run_recon()
    assert counts["missing_payment"] >= 1
    assert counts["amount_mismatch"] >= 1
    assert counts["orphan_payment"] >= 1
    assert counts["policy_inactive"] >= 1


def test_agent_cannot_decide_before_investigate() -> None:
    items = list_exceptions("open")
    target = next(item for item in items if not item["recommendation"])
    try:
        decide(target["id"], "L. Cho", "accept", "ok")
        raised = False
    except ValueError:
        raised = True
    assert raised
    result = investigate(target["id"])
    assert result["auto_pay"] is False
    decide(target["id"], "L. Cho", "escalate", "needs treasury")
    with connect() as conn:
        status = conn.execute("SELECT status FROM exceptions WHERE id = ?", (target["id"],)).fetchone()["status"]
    assert status == "escalated"
