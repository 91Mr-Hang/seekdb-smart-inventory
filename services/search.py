"""SeekDB vector search over live product rows, plus the search audit log."""
from __future__ import annotations

import time
from decimal import Decimal, InvalidOperation
from typing import Any

import pymysql

import db
from embeddings import get_embedder, similarity_from_l2, vector_literal
from errors import BusinessError, ValidationError


SUGGESTED_QUERIES = [
    "适合宿舍使用的便携小台灯",
    "给手机和电脑一起快充的充电头",
    "久坐腰疼，想买个靠垫",
    "清理床单和外套上的头发",
    "冬天在宿舍随时喝热水",
    "安静不打扰室友的无线鼠标",
    "小空间里收纳换季衣服",
    "图书馆学习用的计时器",
]


def _parse_price(raw: Any) -> Decimal | None:
    if raw is None or str(raw).strip() == "":
        return None
    try:
        value = Decimal(str(raw).strip().replace(",", ""))
    except (InvalidOperation, ValueError):
        raise ValidationError({"max_price": "最高价格式不正确"}) from None
    if value < 0 or value > Decimal("999999.99"):
        raise ValidationError({"max_price": "最高价应在 0-999999.99 之间"})
    return value.quantize(Decimal("0.01"))


def _row_to_result(row: dict, rank: int) -> dict:
    distance = row.get("distance")
    similarity = similarity_from_l2(distance)
    if rank == 1:
        label = "最相关"
    elif rank <= 3:
        label = "高度相关"
    elif rank <= 6:
        label = "相关"
    else:
        label = "探索"
    stock = int(row.get("stock") or 0)
    safety = int(row.get("safety_stock") or 0)
    if stock <= 0:
        stock_label, stock_tone = "暂时缺货", "danger"
    elif stock <= safety:
        stock_label, stock_tone = f"仅剩 {stock} {row.get('unit', '件')}", "warning"
    else:
        stock_label, stock_tone = "现货充足", "success"
    row["rank"] = rank
    row["similarity"] = similarity
    row["similarity_pct"] = round(similarity * 100, 1)
    row["distance"] = round(float(distance), 4) if distance is not None else None
    row["rank_label"] = label
    row["stock_label"] = stock_label
    row["stock_tone"] = stock_tone
    return row


def semantic_search(
    user: dict[str, Any],
    query: str,
    *,
    category_id: int | None = None,
    max_price: Decimal | None = None,
    in_stock: bool = False,
    limit: int = 12,
) -> dict:
    query = (query or "").strip()
    if len(query) < 2:
        raise ValidationError({"query": "请至少输入 2 个字符描述你想找的商品"})
    if len(query) > 100:
        raise ValidationError({"query": "检索描述不能超过 100 个字符"})
    limit = max(1, min(int(limit or 12), 20))
    started = time.perf_counter()
    vector = get_embedder().encode_one(query, is_query=True)
    literal = vector_literal(vector)

    where = ["p.status = 'on_sale'", "p.embedding IS NOT NULL"]
    params: list[Any] = []
    structured = False
    if category_id:
        where.append("p.category_id = %s")
        params.append(int(category_id))
        structured = True
    if max_price is not None:
        where.append("p.price <= %s")
        params.append(max_price)
        structured = True
    if in_stock:
        where.append("p.stock > 0")
        structured = True
    clause = " AND ".join(where)
    select = """
        SELECT p.id, p.sku, p.name, p.price, p.stock, p.safety_stock, p.unit,
               p.description, p.image_url, p.status,
               c.name AS category_name, c.icon AS category_icon,
               s.name AS supplier_name,
               l2_distance(p.embedding, %s) AS distance
        FROM products p
        JOIN categories c ON c.id = p.category_id
        JOIN suppliers s ON s.id = p.supplier_id
        WHERE {clause}
        ORDER BY distance {mode}
        LIMIT %s
    """
    rows: list[dict] = []
    mode = "exact"
    try:
        # HNSW approximate ordering is used for pure semantic queries.  When a
        # structured predicate is present we ask for exact ordering so filters
        # cannot be lost by an approximate candidate set.
        if not structured:
            sql = select.format(clause=clause, mode="APPROXIMATE")
            rows = db.fetch_all(sql, [literal] + params + [limit])
            mode = "hnsw"
        if not rows:
            sql = select.format(clause=clause, mode="")
            rows = db.fetch_all(sql, [literal] + params + [limit])
            if mode == "hnsw":
                mode = "exact_fallback"
    except pymysql.err.OperationalError as exc:
        # Index may still be warming right after a batch import.  Exact vector
        # distance is a safe fallback and keeps the user-facing feature usable.
        if exc.args and exc.args[0] == 1210:
            sql = select.format(clause=clause, mode="")
            rows = db.fetch_all(sql, [literal] + params + [limit])
            mode = "exact_fallback"
        else:
            raise

    results = [_row_to_result(row, rank) for rank, row in enumerate(rows, start=1)]
    latency_ms = max(1, int((time.perf_counter() - started) * 1000))
    mode_label = {
        "hnsw": "SeekDB HNSW 近似检索",
        "exact": "SeekDB 精确向量检索",
        "exact_fallback": "HNSW 预热中，已自动切换精确向量检索",
    }[mode]
    try:
        db.execute(
            """
            INSERT INTO search_logs
                (user_id, query_text, result_count, top_product_id, latency_ms)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (user.get("id"), query, len(results), results[0]["id"] if results else None, latency_ms),
        )
    except Exception:
        # Logging must never take the search page down.
        pass
    return {
        "query": query,
        "rows": results,
        "count": len(results),
        "latency_ms": latency_ms,
        "mode": mode,
        "mode_label": mode_label,
        "category_id": category_id or "",
        "max_price": str(max_price) if max_price is not None else "",
        "in_stock": in_stock,
    }


def recent_searches(limit: int = 5, *, user_id: int | None = None) -> list[dict]:
    where = "WHERE s.user_id = %s" if user_id is not None else ""
    params: list[Any] = [user_id] if user_id is not None else []
    params.append(limit)
    return db.fetch_all(
        f"""
        SELECT s.id, s.query_text, s.result_count, s.latency_ms, s.created_at,
               u.display_name, p.name AS top_product_name
        FROM search_logs s
        LEFT JOIN users u ON u.id = s.user_id
        LEFT JOIN products p ON p.id = s.top_product_id
        {where}
        ORDER BY s.created_at DESC, s.id DESC
        LIMIT %s
        """,
        params,
    )


def top_queries(limit: int = 8) -> list[dict]:
    return db.fetch_all(
        """
        SELECT query_text, COUNT(*) AS times, AVG(result_count) AS avg_results,
               AVG(latency_ms) AS avg_latency
        FROM search_logs
        GROUP BY query_text
        ORDER BY times DESC, MAX(created_at) DESC
        LIMIT %s
        """,
        (limit,),
    )
