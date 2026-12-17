"""Purchasing, receiving, outbound and stock ledger services."""
from __future__ import annotations

import math
import secrets
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

import pymysql

import db
from errors import BusinessError, Conflict, NotFound, PermissionDenied, ValidationError
from services import audit

PAGE_SIZE = 15


def _require_staff(user: dict[str, Any]) -> None:
    if user.get("role") not in {"admin", "operator"}:
        raise PermissionDenied("只有管理员或仓库操作员可以执行库存操作")


def _order_no(prefix: str) -> str:
    return f"{prefix}-{datetime.now():%Y%m%d}-{secrets.token_hex(2).upper()}"


def _to_int(value: Any, default: int = -1) -> int:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return default


def _to_money(value: Any) -> Decimal | None:
    try:
        return Decimal(str(value).strip().replace(",", "")).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError, AttributeError):
        return None


def list_purchase_orders(status: str = "all", page: int = 1) -> dict:
    page = max(1, page)
    where = []
    params: list[Any] = []
    if status in {"draft", "received", "cancelled"}:
        where.append("po.status = %s")
        params.append(status)
    clause = ("WHERE " + " AND ".join(where)) if where else ""
    total_row = db.fetch_one(f"SELECT COUNT(*) AS n FROM purchase_orders po {clause}", params)
    total = int(total_row["n"]) if total_row else 0
    rows = db.fetch_all(
        f"""
        SELECT po.id, po.order_no, po.status, po.total_amount, po.created_at, po.received_at,
               s.name AS supplier_name, s.code AS supplier_code,
               u.display_name AS creator_name,
               (SELECT COUNT(*) FROM purchase_order_items poi WHERE poi.order_id = po.id) AS item_count,
               (SELECT COALESCE(SUM(poi.quantity), 0) FROM purchase_order_items poi WHERE poi.order_id = po.id) AS total_qty
        FROM purchase_orders po
        JOIN suppliers s ON s.id = po.supplier_id
        LEFT JOIN users u ON u.id = po.created_by
        {clause}
        ORDER BY po.created_at DESC, po.id DESC
        LIMIT %s OFFSET %s
        """,
        params + [PAGE_SIZE, (page - 1) * PAGE_SIZE],
    )
    return {"rows": rows, "total": total, "page": page, "per_page": PAGE_SIZE,
            "pages": max(1, math.ceil(total / PAGE_SIZE)), "status": status}


def get_purchase_order(order_id: int) -> dict:
    header = db.fetch_one(
        """
        SELECT po.*, s.name AS supplier_name, s.code AS supplier_code,
               s.contact_name, s.phone, u.display_name AS creator_name
        FROM purchase_orders po
        JOIN suppliers s ON s.id = po.supplier_id
        LEFT JOIN users u ON u.id = po.created_by
        WHERE po.id = %s
        """,
        (order_id,),
    )
    if not header:
        raise NotFound("采购单不存在")
    items = db.fetch_all(
        """
        SELECT poi.id, poi.product_id, poi.quantity, poi.unit_cost, poi.received_qty,
               p.sku, p.name, p.unit, p.stock, p.safety_stock, p.status AS product_status
        FROM purchase_order_items poi
        JOIN products p ON p.id = poi.product_id
        WHERE poi.order_id = %s
        ORDER BY poi.id
        """,
        (order_id,),
    )
    movements = db.fetch_all(
        """
        SELECT m.id, m.movement_type, m.quantity, m.before_stock, m.after_stock,
               m.unit_price, m.created_at, p.sku, p.name
        FROM stock_movements m
        JOIN products p ON p.id = m.product_id
        WHERE m.order_no = %s
        ORDER BY m.id
        """,
        (header["order_no"],),
    )
    header["lines"] = items
    header["movements"] = movements
    return header


def create_purchase_order(user: dict[str, Any], supplier_id: int, items: list[dict], remark: str,
                          ip: str | None = None) -> int:
    _require_staff(user)
    supplier = db.fetch_one("SELECT id, code, name, status FROM suppliers WHERE id = %s", (supplier_id,))
    if not supplier:
        raise ValidationError({"supplier_id": "请选择有效的供应商"})
    if supplier["status"] != "active":
        raise Conflict("该供应商已停用，不能创建采购单")
    if not items:
        raise ValidationError({"items": "采购单至少需要一个商品"})
    if len(items) > 20:
        raise ValidationError({"items": "一张采购单最多 20 行商品"})
    if len(remark) > 255:
        raise ValidationError({"remark": "备注不能超过 255 个字符"})

    cleaned: list[dict] = []
    seen: set[int] = set()
    errors: dict[str, str] = {}
    for index, item in enumerate(items, start=1):
        product_id = _to_int(item.get("product_id"), 0)
        quantity = _to_int(item.get("quantity"), -1)
        if product_id <= 0:
            errors[f"item_{index}"] = f"第 {index} 行未选择商品"
            continue
        if product_id in seen:
            errors[f"item_{index}"] = f"第 {index} 行商品重复，请合并数量"
            continue
        seen.add(product_id)
        if quantity <= 0 or quantity > 100000:
            errors[f"item_{index}"] = f"第 {index} 行数量应为 1-100000"
            continue
        product = db.fetch_one(
            "SELECT id, sku, name, cost_price, status FROM products WHERE id = %s", (product_id,)
        )
        if not product:
            errors[f"item_{index}"] = f"第 {index} 行商品不存在"
            continue
        if product["status"] != "on_sale":
            errors[f"item_{index}"] = f"商品 {product['sku']} 已下架，不能采购入库"
            continue
        raw_cost = item.get("unit_cost")
        unit_cost = _to_money(raw_cost) if str(raw_cost or "").strip() else product["cost_price"]
        if unit_cost is None or unit_cost < 0 or unit_cost > Decimal("999999.99"):
            errors[f"item_{index}"] = f"第 {index} 行进价不合法"
            continue
        cleaned.append({
            "product_id": product_id, "sku": product["sku"], "name": product["name"],
            "quantity": quantity, "unit_cost": unit_cost,
        })
    if errors:
        raise ValidationError(errors)
    total = sum((item["unit_cost"] * item["quantity"] for item in cleaned), Decimal("0.00"))
    order_no = _order_no("PO")

    try:
        with db.transaction() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO purchase_orders
                        (order_no, supplier_id, status, total_amount, created_by, remark)
                    VALUES (%s, %s, 'draft', %s, %s, %s)
                    """,
                    (order_no, supplier_id, total, user["id"], remark),
                )
                order_id = int(cur.lastrowid)
                for item in cleaned:
                    cur.execute(
                        """
                        INSERT INTO purchase_order_items
                            (order_id, product_id, quantity, unit_cost, received_qty)
                        VALUES (%s, %s, %s, %s, 0)
                        """,
                        (order_id, item["product_id"], item["quantity"], item["unit_cost"]),
                    )
                audit.write(conn, user, "PO_CREATE", "purchase_order", order_id,
                            f"创建采购单 {order_no}，供应商 {supplier['name']}，{len(cleaned)} 行，金额 {total}", ip)
        return order_id
    except pymysql.err.IntegrityError as exc:
        if exc.args and exc.args[0] == 1062:
            raise Conflict("采购单号重复，请重试") from None
        raise


def receive_purchase_order(user: dict[str, Any], order_id: int, ip: str | None = None) -> dict:
    _require_staff(user)
    with db.transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, order_no, supplier_id, status, total_amount FROM purchase_orders WHERE id = %s FOR UPDATE",
                (order_id,),
            )
            order = cur.fetchone()
            if not order:
                raise NotFound("采购单不存在")
            if order["status"] == "received":
                raise Conflict("该采购单已经入库，不能重复操作")
            if order["status"] == "cancelled":
                raise Conflict("该采购单已取消，不能入库")
            cur.execute(
                """
                SELECT poi.id, poi.product_id, poi.quantity, poi.unit_cost, poi.received_qty,
                       p.sku, p.name, p.stock, p.status AS product_status
                FROM purchase_order_items poi
                JOIN products p ON p.id = poi.product_id
                WHERE poi.order_id = %s
                ORDER BY poi.product_id
                """,
                (order_id,),
            )
            items = list(cur.fetchall())
            if not items:
                raise Conflict("采购单没有商品明细，不能入库")

            # Lock every involved product in a deterministic order.  This is
            # the key to making concurrent receives/outbounds consistent and
            # avoiding lock-order deadlocks.
            product_ids = [item["product_id"] for item in items]
            placeholders = ",".join(["%s"] * len(product_ids))
            cur.execute(
                f"SELECT id, sku, name, stock, status FROM products WHERE id IN ({placeholders}) "
                "ORDER BY id FOR UPDATE",
                product_ids,
            )
            products = {row["id"]: row for row in cur.fetchall()}
            for item in items:
                product = products.get(item["product_id"])
                if not product:
                    raise Conflict(f"采购单中的商品 {item['sku']} 已被删除，无法入库")
                if product["status"] != "on_sale":
                    raise Conflict(f"商品 {product['sku']} 已下架，不能入库")
                if item["received_qty"] != 0:
                    raise Conflict(f"商品 {product['sku']} 已经入库，不能重复操作")
                if product["stock"] + item["quantity"] > 1_000_000:
                    raise Conflict(f"商品 {product['sku']} 入库后库存超过上限")

            total = Decimal("0.00")
            for item in items:
                product = products[item["product_id"]]
                before = int(product["stock"])
                after = before + int(item["quantity"])
                cur.execute("UPDATE products SET stock = %s WHERE id = %s", (after, item["product_id"]))
                cur.execute(
                    """
                    INSERT INTO stock_movements
                        (product_id, movement_type, quantity, before_stock, after_stock,
                         unit_price, ref_type, ref_id, order_no, operator_id, remark)
                    VALUES (%s, 'in', %s, %s, %s, %s, 'purchase', %s, %s, %s, %s)
                    """,
                    (item["product_id"], item["quantity"], before, after, item["unit_cost"],
                     order_id, order["order_no"], user["id"], "采购订单验收入库"),
                )
                cur.execute(
                    "UPDATE purchase_order_items SET received_qty = quantity WHERE id = %s",
                    (item["id"],),
                )
                total += Decimal(str(item["unit_cost"])) * int(item["quantity"])
                product["stock"] = after

            cur.execute(
                "UPDATE purchase_orders SET status = 'received', received_at = NOW(), total_amount = %s WHERE id = %s",
                (total, order_id),
            )
            audit.write(conn, user, "PO_RECEIVE", "purchase_order", order_id,
                        f"确认入库 {order['order_no']}，{len(items)} 个商品，金额 {total}", ip)
    return {"order_id": order_id, "order_no": order["order_no"], "line_count": len(items), "total": total}


def cancel_purchase_order(user: dict[str, Any], order_id: int, ip: str | None = None) -> None:
    _require_staff(user)
    with db.transaction() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, order_no, status FROM purchase_orders WHERE id = %s FOR UPDATE", (order_id,))
            order = cur.fetchone()
            if not order:
                raise NotFound("采购单不存在")
            if order["status"] != "draft":
                raise Conflict("只有草稿采购单可以取消")
            cur.execute("UPDATE purchase_orders SET status = 'cancelled' WHERE id = %s", (order_id,))
            audit.write(conn, user, "PO_CANCEL", "purchase_order", order_id,
                        f"取消采购单 {order['order_no']}", ip)


def outbound(user: dict[str, Any], product_id: int, quantity: int, remark: str = "",
             ip: str | None = None) -> dict:
    _require_staff(user)
    if quantity <= 0 or quantity > 100000:
        raise ValidationError({"quantity": "出库数量应为 1-100000"})
    if len(remark) > 255:
        raise ValidationError({"remark": "备注不能超过 255 个字符"})
    order_no = _order_no("SO")
    with db.transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, sku, name, stock, safety_stock, status, price, unit FROM products WHERE id = %s FOR UPDATE",
                (product_id,),
            )
            product = cur.fetchone()
            if not product:
                raise NotFound("商品不存在")
            if product["status"] != "on_sale":
                raise Conflict("商品已下架，不能出库")
            before = int(product["stock"])
            if quantity > before:
                raise Conflict(f"库存不足：{product['name']} 当前仅有 {before} {product['unit']}，"
                               f"本次申请 {quantity} {product['unit']}")
            after = before - quantity
            cur.execute("UPDATE products SET stock = %s WHERE id = %s", (after, product_id))
            cur.execute(
                """
                INSERT INTO stock_movements
                    (product_id, movement_type, quantity, before_stock, after_stock,
                     unit_price, ref_type, order_no, operator_id, remark)
                VALUES (%s, 'out', %s, %s, %s, %s, 'sale', %s, %s, %s)
                """,
                (product_id, quantity, before, after, product["price"], order_no, user["id"],
                 remark or "销售出库"),
            )
            movement_id = int(cur.lastrowid)
            audit.write(conn, user, "OUTBOUND", "product", product_id,
                        f"销售出库 {product['sku']} × {quantity}，库存 {before} → {after}，单号 {order_no}", ip)
    return {
        "product_id": product_id, "sku": product["sku"], "name": product["name"],
        "quantity": quantity, "before": before, "after": after, "unit": product["unit"],
        "order_no": order_no, "movement_id": movement_id,
    }


def list_movements(filters: dict[str, Any]) -> dict:
    page = max(1, _to_int(filters.get("page"), 1))
    where: list[str] = []
    params: list[Any] = []
    q = (filters.get("q") or "").strip()
    if q:
        like = f"%{q}%"
        where.append("(p.name LIKE %s OR p.sku LIKE %s OR m.order_no LIKE %s)")
        params.extend([like, like, like])
    kind = (filters.get("type") or "all").strip()
    if kind in {"in", "out"}:
        where.append("m.movement_type = %s")
        params.append(kind)
    date_from = (filters.get("date_from") or "").strip()
    date_to = (filters.get("date_to") or "").strip()
    if date_from:
        where.append("m.created_at >= %s")
        params.append(f"{date_from} 00:00:00")
    if date_to:
        where.append("m.created_at <= %s")
        params.append(f"{date_to} 23:59:59")
    clause = ("WHERE " + " AND ".join(where)) if where else ""
    total_row = db.fetch_one(f"SELECT COUNT(*) AS n FROM stock_movements m JOIN products p ON p.id = m.product_id {clause}", params)
    total = int(total_row["n"]) if total_row else 0
    items = db.fetch_all(
        f"""
        SELECT m.id, m.movement_type, m.quantity, m.before_stock, m.after_stock,
               m.unit_price, m.ref_type, m.order_no, m.remark, m.created_at,
               p.id AS product_id, p.sku, p.name AS product_name, p.unit,
               c.name AS category_name, u.display_name AS operator_name
        FROM stock_movements m
        JOIN products p ON p.id = m.product_id
        JOIN categories c ON c.id = p.category_id
        LEFT JOIN users u ON u.id = m.operator_id
        {clause}
        ORDER BY m.created_at DESC, m.id DESC
        LIMIT %s OFFSET %s
        """,
        params + [PAGE_SIZE, (page - 1) * PAGE_SIZE],
    )
    return {"rows": items, "total": total, "page": page, "per_page": PAGE_SIZE,
            "pages": max(1, math.ceil(total / PAGE_SIZE)),
            "filters": {"q": q, "type": kind, "date_from": date_from, "date_to": date_to}}


def recent_movements(limit: int = 6) -> list[dict]:
    return db.fetch_all(
        """
        SELECT m.id, m.movement_type, m.quantity, m.before_stock, m.after_stock,
               m.created_at, m.order_no, p.sku, p.name, u.display_name AS operator_name
        FROM stock_movements m
        JOIN products p ON p.id = m.product_id
        LEFT JOIN users u ON u.id = m.operator_id
        ORDER BY m.created_at DESC, m.id DESC
        LIMIT %s
        """,
        (limit,),
    )


def low_stock(limit: int | None = None) -> list[dict]:
    sql = """
        SELECT id, sku, name, category_name, stock, safety_stock, unit, stock_status
        FROM v_low_stock
        ORDER BY CASE WHEN stock_status = 'out' THEN 0 ELSE 1 END, stock ASC
    """
    params: tuple = ()
    if limit:
        sql += " LIMIT %s"
        params = (limit,)
    return db.fetch_all(sql, params)
