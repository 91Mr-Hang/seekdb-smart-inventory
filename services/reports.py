"""Dashboard and report queries (JOIN + aggregation)."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

import db
from services import inventory, products, search


def _month_labels(count: int = 6) -> list[str]:
    today = date.today()
    labels = []
    year, month = today.year, today.month
    for _ in range(count):
        labels.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    return list(reversed(labels))


def monthly_flow(months: int = 6) -> list[dict]:
    rows = db.fetch_all("SELECT * FROM v_monthly_flow ORDER BY month")
    indexed = {row["month"]: row for row in rows}
    result = []
    for label in _month_labels(months):
        row = indexed.get(label, {})
        result.append({
            "month": label,
            "label": f"{int(label[5:7])}月",
            "inbound_qty": int(row.get("inbound_qty") or 0),
            "outbound_qty": int(row.get("outbound_qty") or 0),
            "inbound_amount": Decimal(str(row.get("inbound_amount") or 0)),
            "outbound_amount": Decimal(str(row.get("outbound_amount") or 0)),
        })
    return result


def summary(user: dict[str, Any]) -> dict:
    row = db.fetch_one(
        """
        SELECT COUNT(*) AS product_count,
               COALESCE(SUM(stock), 0) AS stock_qty,
               COALESCE(SUM(price * stock), 0) AS retail_value,
               COALESCE(SUM(cost_price * stock), 0) AS cost_value,
               SUM(CASE WHEN stock = 0 THEN 1 ELSE 0 END) AS out_count,
               SUM(CASE WHEN stock > 0 AND stock <= safety_stock THEN 1 ELSE 0 END) AS low_count
        FROM products
        WHERE status = 'on_sale'
        """
    ) or {}
    month = db.fetch_one(
        """
        SELECT
            COALESCE(SUM(CASE WHEN movement_type = 'in' THEN quantity ELSE 0 END), 0) AS inbound_qty,
            COALESCE(SUM(CASE WHEN movement_type = 'out' THEN quantity ELSE 0 END), 0) AS outbound_qty
        FROM stock_movements
        WHERE DATE_FORMAT(created_at, '%%Y-%%m') = DATE_FORMAT(NOW(), '%%Y-%%m')
        """
    ) or {}
    is_staff = user.get("role") in {"admin", "operator"}
    return {
        "product_count": int(row.get("product_count") or 0),
        "stock_qty": int(row.get("stock_qty") or 0),
        "retail_value": Decimal(str(row.get("retail_value") or 0)),
        "cost_value": Decimal(str(row.get("cost_value") or 0)) if is_staff else None,
        "value": Decimal(str(row.get("cost_value") or 0)) if is_staff else Decimal(str(row.get("retail_value") or 0)),
        "value_label": "库存成本" if is_staff else "在售货值",
        "out_count": int(row.get("out_count") or 0),
        "low_count": int(row.get("low_count") or 0),
        "month_inbound": int(month.get("inbound_qty") or 0),
        "month_outbound": int(month.get("outbound_qty") or 0),
    }


def category_stats() -> list[dict]:
    return db.fetch_all("SELECT * FROM v_category_stats ORDER BY category_id")


def supplier_stats() -> list[dict]:
    return db.fetch_all("SELECT * FROM v_supplier_stats ORDER BY received_amount DESC, supplier_id")


def stock_distribution() -> list[dict]:
    row = db.fetch_one(
        """
        SELECT
            SUM(CASE WHEN stock > safety_stock THEN 1 ELSE 0 END) AS normal_cnt,
            SUM(CASE WHEN stock > 0 AND stock <= safety_stock THEN 1 ELSE 0 END) AS low_cnt,
            SUM(CASE WHEN stock = 0 THEN 1 ELSE 0 END) AS out_cnt
        FROM products WHERE status = 'on_sale'
        """
    ) or {}
    normal = int(row.get("normal_cnt") or 0)
    low = int(row.get("low_cnt") or 0)
    out = int(row.get("out_cnt") or 0)
    total = max(1, normal + low + out)
    return [
        {"key": "normal", "label": "库存健康", "count": normal, "pct": round(normal * 100 / total)},
        {"key": "low", "label": "低库存", "count": low, "pct": round(low * 100 / total)},
        {"key": "out", "label": "缺货", "count": out, "pct": round(out * 100 / total)},
    ]


def top_outbound(limit: int = 8) -> list[dict]:
    return db.fetch_all(
        """
        SELECT p.sku, p.name, p.unit, c.name AS category_name,
               SUM(m.quantity) AS out_qty,
               ROUND(SUM(m.quantity * COALESCE(m.unit_price, 0)), 2) AS out_amount
        FROM stock_movements m
        JOIN products p ON p.id = m.product_id
        JOIN categories c ON c.id = p.category_id
        WHERE m.movement_type = 'out'
        GROUP BY p.id, p.sku, p.name, p.unit, c.name
        ORDER BY out_qty DESC, out_amount DESC
        LIMIT %s
        """,
        (limit,),
    )


def search_stats() -> dict:
    row = db.fetch_one(
        """
        SELECT COUNT(*) AS total,
               COALESCE(AVG(latency_ms), 0) AS avg_latency,
               SUM(CASE WHEN result_count = 0 THEN 1 ELSE 0 END) AS zero_results,
               COALESCE(MAX(latency_ms), 0) AS max_latency
        FROM search_logs
        """
    ) or {}
    return {
        "total": int(row.get("total") or 0),
        "avg_latency": round(float(row.get("avg_latency") or 0), 1),
        "zero_results": int(row.get("zero_results") or 0),
        "max_latency": int(row.get("max_latency") or 0),
        "top_queries": search.top_queries(8),
    }


def dashboard(user: dict[str, Any]) -> dict:
    is_staff = user.get("role") in {"admin", "operator"}
    monthly = monthly_flow(6)
    categories = category_stats()
    data = {
        "summary": summary(user),
        "categories": categories,
        "monthly": monthly,
        "low_stock": inventory.low_stock(6),
        "recent_searches": search.recent_searches(4, user_id=None if is_staff else user["id"]),
        "stock_distribution": stock_distribution(),
        "is_staff": is_staff,
        "max_flow": max(1, max(
            [int(row["inbound_qty"]) for row in monthly] + [int(row["outbound_qty"]) for row in monthly]
        )),
        "max_category": max(1, max([int(row["stock_qty"] or 0) for row in categories] or [1])),
    }
    if is_staff:
        data["recent_movements"] = inventory.recent_movements(6)
    else:
        data["recent_products"] = products.list_products(user, {"sort": "updated", "page": 1})["rows"][:5]
    return data


def report_data(user: dict[str, Any]) -> dict:
    monthly = monthly_flow(6)
    return {
        "summary": summary(user),
        "categories": category_stats(),
        "suppliers": supplier_stats(),
        "monthly": monthly,
        "max_flow": max(1, max(
            [int(row["inbound_qty"]) for row in monthly] + [int(row["outbound_qty"]) for row in monthly]
        )),
        "top_outbound": top_outbound(8),
        "search_stats": search_stats(),
        "low_stock": inventory.low_stock(),
        "stock_distribution": stock_distribution(),
    }
