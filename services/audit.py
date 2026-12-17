"""Audit log helpers.

The write helper accepts a connection so the audit row can be committed in the
same transaction as the business change.  Login failures use the standalone
helper because no business transaction exists.
"""
from __future__ import annotations

from typing import Any

import db


def write(
    conn,
    user: dict[str, Any] | None,
    action: str,
    entity_type: str | None = None,
    entity_id: int | None = None,
    detail: str | None = None,
    ip: str | None = None,
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO audit_logs (user_id, username, action, entity_type, entity_id, detail, ip)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                (user or {}).get("id"),
                (user or {}).get("username"),
                action,
                entity_type,
                entity_id,
                detail,
                ip,
            ),
        )


def write_standalone(
    user: dict[str, Any] | None,
    action: str,
    entity_type: str | None = None,
    entity_id: int | None = None,
    detail: str | None = None,
    ip: str | None = None,
) -> None:
    conn = db.connect(autocommit=True)
    try:
        write(conn, user, action, entity_type, entity_id, detail, ip)
    finally:
        conn.close()


def list_logs(page: int = 1, per_page: int = 30, action: str | None = None) -> dict:
    page = max(1, page)
    offset = (page - 1) * per_page
    where = []
    params: list[Any] = []
    if action:
        where.append("action = %s")
        params.append(action)
    clause = ("WHERE " + " AND ".join(where)) if where else ""
    total_row = db.fetch_one(f"SELECT COUNT(*) AS n FROM audit_logs {clause}", params)
    total = int(total_row["n"]) if total_row else 0
    rows = db.fetch_all(
        f"""
        SELECT id, user_id, username, action, entity_type, entity_id, detail, ip, created_at
        FROM audit_logs {clause}
        ORDER BY created_at DESC, id DESC
        LIMIT %s OFFSET %s
        """,
        params + [per_page, offset],
    )
    return {"rows": rows, "total": total, "page": page, "per_page": per_page,
            "pages": max(1, (total + per_page - 1) // per_page), "action": action or ""}
