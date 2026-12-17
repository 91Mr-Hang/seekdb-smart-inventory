"""Supplier management."""
from __future__ import annotations

import re
from typing import Any

import pymysql

import db
from errors import Conflict, NotFound, PermissionDenied, ValidationError
from services import audit

CODE_RE = re.compile(r"^[A-Z0-9][A-Z0-9-]{1,19}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _require_admin(user: dict[str, Any]) -> None:
    if user.get("role") != "admin":
        raise PermissionDenied("只有管理员可以维护供应商")


def list_suppliers(filters: dict[str, Any]) -> list[dict]:
    where = []
    params: list[Any] = []
    q = (filters.get("q") or "").strip()
    if q:
        like = f"%{q}%"
        where.append("(s.name LIKE %s OR s.code LIKE %s OR s.contact_name LIKE %s)")
        params.extend([like, like, like])
    status = (filters.get("status") or "all").strip()
    if status in {"active", "inactive"}:
        where.append("s.status = %s")
        params.append(status)
    clause = ("WHERE " + " AND ".join(where)) if where else ""
    return db.fetch_all(
        f"""
        SELECT s.id, s.code, s.name, s.contact_name, s.phone, s.email, s.address,
               s.status, s.created_at,
               v.po_count, v.received_amount, v.last_received_at,
               (SELECT COUNT(*) FROM products p WHERE p.supplier_id = s.id) AS product_count
        FROM suppliers s
        LEFT JOIN v_supplier_stats v ON v.supplier_id = s.id
        {clause}
        ORDER BY CASE WHEN s.status = 'active' THEN 0 ELSE 1 END, s.code
        """,
        params,
    )


def get_supplier(supplier_id: int) -> dict:
    row = db.fetch_one(
        """
        SELECT s.*, v.po_count, v.received_amount, v.last_received_at
        FROM suppliers s
        LEFT JOIN v_supplier_stats v ON v.supplier_id = s.id
        WHERE s.id = %s
        """,
        (supplier_id,),
    )
    if not row:
        raise NotFound("供应商不存在")
    return row


def active_suppliers() -> list[dict]:
    return db.fetch_all(
        "SELECT id, code, name FROM suppliers WHERE status = 'active' ORDER BY name"
    )


def _validate(form: dict, *, supplier_id: int | None = None) -> dict:
    errors: dict[str, str] = {}
    code = (form.get("code") or "").strip().upper()
    name = (form.get("name") or "").strip()
    contact = (form.get("contact_name") or "").strip()
    phone = (form.get("phone") or "").strip()
    email = (form.get("email") or "").strip()
    address = (form.get("address") or "").strip()
    status = (form.get("status") or "active").strip()

    if not CODE_RE.match(code):
        errors["code"] = "编码需为 2-20 位大写字母、数字或短横线"
    if len(name) < 2 or len(name) > 100:
        errors["name"] = "供应商名称长度应为 2-100 个字符"
    if len(contact) > 50:
        errors["contact_name"] = "联系人不能超过 50 个字符"
    if len(phone) > 30:
        errors["phone"] = "联系电话不能超过 30 个字符"
    if email and (len(email) > 100 or not EMAIL_RE.match(email)):
        errors["email"] = "邮箱格式不正确"
    if len(address) > 200:
        errors["address"] = "地址不能超过 200 个字符"
    if status not in {"active", "inactive"}:
        errors["status"] = "状态不合法"

    if supplier_id is None:
        if db.fetch_one("SELECT id FROM suppliers WHERE code = %s", (code,)):
            errors["code"] = "该供应商编码已存在"
    else:
        if db.fetch_one("SELECT id FROM suppliers WHERE code = %s AND id <> %s", (code, supplier_id)):
            errors["code"] = "该供应商编码已被使用"

    if errors:
        raise ValidationError(errors)
    return {
        "code": code, "name": name, "contact_name": contact, "phone": phone,
        "email": email, "address": address, "status": status,
    }


def create_supplier(user: dict[str, Any], form: dict, ip: str | None = None) -> int:
    _require_admin(user)
    payload = _validate(form)
    try:
        with db.transaction() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO suppliers (code, name, contact_name, phone, email, address, status)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (payload["code"], payload["name"], payload["contact_name"], payload["phone"],
                     payload["email"], payload["address"], payload["status"]),
                )
                supplier_id = int(cur.lastrowid)
                audit.write(conn, user, "SUPPLIER_CREATE", "supplier", supplier_id,
                            f"新建供应商 {payload['code']} {payload['name']}", ip)
        return supplier_id
    except pymysql.err.IntegrityError as exc:
        if exc.args and exc.args[0] == 1062:
            raise ValidationError({"code": "该供应商编码已存在"}) from None
        raise


def update_supplier(user: dict[str, Any], supplier_id: int, form: dict, ip: str | None = None) -> None:
    _require_admin(user)
    existing = get_supplier(supplier_id)
    payload = _validate(form, supplier_id=supplier_id)
    if existing["status"] == "active" and payload["status"] == "inactive":
        draft = db.fetch_one(
            "SELECT COUNT(*) AS n FROM purchase_orders WHERE supplier_id = %s AND status = 'draft'",
            (supplier_id,),
        )
        if draft and int(draft["n"]) > 0:
            raise Conflict("该供应商还有草稿采购单，不能停用")
    try:
        with db.transaction() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE suppliers
                    SET code = %s, name = %s, contact_name = %s, phone = %s,
                        email = %s, address = %s, status = %s
                    WHERE id = %s
                    """,
                    (payload["code"], payload["name"], payload["contact_name"], payload["phone"],
                     payload["email"], payload["address"], payload["status"], supplier_id),
                )
                audit.write(conn, user, "SUPPLIER_UPDATE", "supplier", supplier_id,
                            f"更新供应商 {payload['code']} {payload['name']}", ip)
    except pymysql.err.IntegrityError as exc:
        if exc.args and exc.args[0] == 1062:
            raise ValidationError({"code": "该供应商编码已被使用"}) from None
        raise
