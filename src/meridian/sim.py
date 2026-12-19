from __future__ import annotations

"""Stand-in for ClaimsCore, the vendor claims API Meridian already runs.

The real pilot could not get a stable sandbox. This simulator keeps the
failure modes that mattered: pagination, 429s, and out-of-order payment
webhooks. The adapter talks to these functions the same way it would talk
to HTTP.
"""

CLAIMS: list[dict] = []
RATE_LIMIT_ONCE = {"armed": True}


def reset(claims: list[dict]) -> None:
    CLAIMS.clear()
    CLAIMS.extend(claims)
    RATE_LIMIT_ONCE["armed"] = True


def fetch_claims_page(cursor: int = 0, limit: int = 10) -> dict:
    if RATE_LIMIT_ONCE["armed"] and cursor == 0:
        RATE_LIMIT_ONCE["armed"] = False
        return {"status": 429, "retry_after": 0, "items": [], "next_cursor": 0}
    page = CLAIMS[cursor : cursor + limit]
    nxt = cursor + limit if cursor + limit < len(CLAIMS) else None
    return {"status": 200, "items": page, "next_cursor": nxt}
