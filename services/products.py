"""Product catalogue, validation and vector maintenance."""
from __future__ import annotations

import math
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import pymysql

import config
import db
from embeddings import get_embedder, product_text, similarity_from_l2, vector_literal
from errors import Conflict, NotFound, PermissionDenied, ValidationError
from services import audit

SKU_RE = re.compile(r"^[A-Z0-9][A-Z0-9-]{2,31}$")
VALID_STATUS = {"on_sale", "off_sale"}
PAGE_SIZE = 12


def _is_staff(user: dict[str, Any]) -> bool:
    return user.get("role") in {"admin", "operator"}


def _require_admin(user: dict[str, Any]) -> None:
    if user.get("role") != "admin":
        raise PermissionDenied("只有管理员可以维护商品档案")


def categories() -> list[dict]:
    return db.fetch_all("SELECT id, name, icon FROM categories ORDER BY sort_order, id")


def active_suppliers() -> list[dict]:
    return db.fetch_all(
        "SELECT id, code, name FROM suppliers WHERE status = 'active' ORDER BY name"
    )


def all_suppliers() -> list[dict]:
    return db.fetch_all("SELECT id, code, name, status FROM suppliers ORDER BY code")


def _select_fields(user: dict[str, Any]) -> str:
    cost = "p.cost_price" if _is_staff(user) else "NULL AS cost_price"
    return f"""
        p.id, p.sku, p.name, p.category_id, p.supplier_id, p.price, {cost},
        p.stock, p.safety_stock, p.unit, p.description, p.image_url, p.status,
        p.created_at, p.updated_at,
        c.name AS category_name, c.icon AS category_icon,
        s.name AS supplier_name, s.code AS supplier_code,
        CASE WHEN p.stock = 0 THEN 'out'
             WHEN p.stock <= p.safety_stock THEN 'low'
             ELSE 'normal' END AS stock_status
    """


def list_products(user: dict[str, Any], filters: dict[str, Any]) -> dict:
    page = max(1, _to_int(filters.get("page"), 1))
    per_page = PAGE_SIZE
    where: list[str] = []
    params: list[Any] = []

    if user["role"] == "viewer":
        where.append("p.status = 'on_sale'")
    else:
        status = (filters.get("status") or "all").strip()
        if status in VALID_STATUS:
            where.append("p.status = %s")
            params.append(status)
        elif status != "all":
            status = "all"

    q = (filters.get("q") or "").strip()
    if q:
        like = f"%{q}%"
        where.append("(p.name LIKE %s OR p.sku LIKE %s OR p.description LIKE %s)")
        params.extend([like, like, like])

    category_id = _to_int(filters.get("category_id"), 0)
    if category_id:
        where.append("p.category_id = %s")
        params.append(category_id)

    supplier_id = _to_int(filters.get("supplier_id"), 0)
    if supplier_id:
        where.append("p.supplier_id = %s")
        params.append(supplier_id)

    stock_filter = (filters.get("stock") or "all").strip()
    if stock_filter == "low":
        where.append("p.stock > 0 AND p.stock <= p.safety_stock")
    elif stock_filter == "out":
        where.append("p.stock = 0")
    elif stock_filter == "normal":
        where.append("p.stock > p.safety_stock")

    price_min = _to_decimal_or_none(filters.get("price_min"))
    price_max = _to_decimal_or_none(filters.get("price_max"))
    if price_min is not None:
        where.append("p.price >= %s")
        params.append(price_min)
    if price_max is not None:
        where.append("p.price <= %s")
        params.append(price_max)

    clause = ("WHERE " + " AND ".join(where)) if where else ""
    total_row = db.fetch_one(f"SELECT COUNT(*) AS n FROM products p {clause}", params)
    total = int(total_row["n"]) if total_row else 0

    sort = (filters.get("sort") or "updated").strip()
    order_by = {
        "updated": "p.updated_at DESC, p.id DESC",
        "name": "p.name ASC",
        "stock_asc": "p.stock ASC, p.name ASC",
        "stock_desc": "p.stock DESC, p.name ASC",
        "price_asc": "p.price ASC",
        "price_desc": "p.price DESC",
    }.get(sort, "p.updated_at DESC, p.id DESC")

    offset = (page - 1) * per_page
    items = db.fetch_all(
        f"""
        SELECT {_select_fields(user)}
        FROM products p
        JOIN categories c ON c.id = p.category_id
        JOIN suppliers s ON s.id = p.supplier_id
        {clause}
        ORDER BY {order_by}
        LIMIT %s OFFSET %s
        """,
        params + [per_page, offset],
    )
    pages = max(1, math.ceil(total / per_page))
    if page > pages and total:
        page = pages
        offset = (page - 1) * per_page
        items = db.fetch_all(
            f"""
            SELECT {_select_fields(user)}
            FROM products p
            JOIN categories c ON c.id = p.category_id
            JOIN suppliers s ON s.id = p.supplier_id
            {clause}
            ORDER BY {order_by}
            LIMIT %s OFFSET %s
            """,
            params + [per_page, offset],
        )
    return {
        "rows": items,
        "total": total,
        "page": page,
        "per_page": per_page,
        "pages": pages,
        "filters": {
            "q": q,
            "category_id": category_id or "",
            "supplier_id": supplier_id or "",
            "stock": stock_filter,
            "status": (filters.get("status") or "all") if _is_staff(user) else "on_sale",
            "price_min": filters.get("price_min") or "",
            "price_max": filters.get("price_max") or "",
            "sort": sort,
        },
    }


def get_product(user: dict[str, Any], product_id: int) -> dict:
    row = db.fetch_one(
        f"""
        SELECT {_select_fields(user)}
        FROM products p
        JOIN categories c ON c.id = p.category_id
        JOIN suppliers s ON s.id = p.supplier_id
        WHERE p.id = %s
        """,
        (product_id,),
    )
    if not row:
        raise NotFound("商品不存在或已被删除")
    if user["role"] == "viewer" and row["status"] != "on_sale":
        raise NotFound("商品不存在或已下架")
    return row


def get_form_data(product_id: int | None = None) -> dict:
    product = None
    if product_id:
        product = db.fetch_one(
            """
            SELECT id, sku, name, category_id, supplier_id, price, cost_price,
                   stock, safety_stock, unit, description, image_url, status
            FROM products WHERE id = %s
            """,
            (product_id,),
        )
        if not product:
            raise NotFound("商品不存在")
    return {
        "product": product,
        "categories": categories(),
        "suppliers": active_suppliers(),
        "all_suppliers": all_suppliers(),
    }


def _to_int(value: Any, default: int = 0) -> int:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return default


def _to_decimal_or_none(value: Any) -> Decimal | None:
    if value is None or str(value).strip() == "":
        return None
    try:
        return Decimal(str(value).strip().replace(",", ""))
    except (InvalidOperation, ValueError):
        return None


def _parse_money(raw: Any, field: str, *, minimum: str = "0", maximum: str = "999999.99") -> Decimal:
    if raw is None or str(raw).strip() == "":
        raise ValidationError({field: "请输入金额"})
    try:
        value = Decimal(str(raw).strip().replace(",", ""))
    except (InvalidOperation, ValueError):
        raise ValidationError({field: "金额格式不正确"}) from None
    if value < Decimal(minimum) or value > Decimal(maximum):
        raise ValidationError({field: f"金额应在 {minimum} 到 {maximum} 之间"})
    return value.quantize(Decimal("0.01"))


def validate_payload(form: dict, *, product_id: int | None = None) -> dict:
    errors: dict[str, str] = {}
    sku = (form.get("sku") or "").strip().upper()
    name = (form.get("name") or "").strip()
    unit = (form.get("unit") or "件").strip() or "件"
    description = (form.get("description") or "").strip()
    status = (form.get("status") or "on_sale").strip()

    if not SKU_RE.match(sku):
        errors["sku"] = "SKU 需为 3-32 位大写字母、数字或短横线，且以字母或数字开头"
    if len(name) < 2 or len(name) > 120:
        errors["name"] = "商品名称长度应为 2-120 个字符"
    if len(unit) > 16:
        errors["unit"] = "单位不能超过 16 个字符"
    if len(description) > 2000:
        errors["description"] = "商品简介不能超过 2000 个字符"
    if status not in VALID_STATUS:
        errors["status"] = "商品状态不合法"

    price = cost = Decimal("0")
    try:
        price = _parse_money(form.get("price"), "price")
    except ValidationError as exc:
        errors.update(exc.errors)
    try:
        cost = _parse_money(form.get("cost_price"), "cost_price")
    except ValidationError as exc:
        errors.update(exc.errors)
    if "price" not in errors and "cost_price" not in errors and cost > price:
        errors["cost_price"] = "成本价不能高于销售价"

    safety_stock = _to_int(form.get("safety_stock"), -1)
    if safety_stock < 0 or safety_stock > 1_000_000:
        errors["safety_stock"] = "安全库存应为 0-1000000 的整数"

    category_id = _to_int(form.get("category_id"), 0)
    supplier_id = _to_int(form.get("supplier_id"), 0)
    if not db.fetch_one("SELECT id FROM categories WHERE id = %s", (category_id,)):
        errors["category_id"] = "请选择有效的商品分类"
    supplier = db.fetch_one("SELECT id, status FROM suppliers WHERE id = %s", (supplier_id,))
    if not supplier:
        errors["supplier_id"] = "请选择有效的供应商"
    elif supplier["status"] != "active":
        errors["supplier_id"] = "该供应商已停用，不能新建或修改商品"

    if product_id is None:
        if db.fetch_one("SELECT id FROM products WHERE sku = %s", (sku,)):
            errors["sku"] = "该 SKU 已存在"
    else:
        if db.fetch_one("SELECT id FROM products WHERE sku = %s AND id <> %s", (sku, product_id)):
            errors["sku"] = "该 SKU 已被其他商品使用"

    if errors:
        raise ValidationError(errors)
    return {
        "sku": sku,
        "name": name,
        "category_id": category_id,
        "supplier_id": supplier_id,
        "price": price,
        "cost_price": cost,
        "safety_stock": safety_stock,
        "unit": unit,
        "description": description,
        "status": status,
    }


def _default_image(sku: str) -> str:
    candidate = config.PRODUCT_IMAGE_DIR / f"{sku}.svg"
    if candidate.exists():
        return f"/static/products/{sku}.svg"
    return "/static/products/default.svg"


def create_product(user: dict[str, Any], form: dict, ip: str | None = None) -> int:
    _require_admin(user)
    payload = validate_payload(form)
    vector = get_embedder().encode_one(product_text(payload["name"], payload["description"]))
    literal = vector_literal(vector)
    image_url = _default_image(payload["sku"])
    try:
        with db.transaction() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO products
                        (sku, name, category_id, supplier_id, price, cost_price, stock,
                         safety_stock, unit, description, image_url, status, embedding)
                    VALUES (%s, %s, %s, %s, %s, %s, 0, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        payload["sku"], payload["name"], payload["category_id"], payload["supplier_id"],
                        payload["price"], payload["cost_price"], payload["safety_stock"], payload["unit"],
                        payload["description"], image_url, payload["status"], literal,
                    ),
                )
                product_id = int(cur.lastrowid)
                audit.write(conn, user, "PRODUCT_CREATE", "product", product_id,
                            f"新建商品 {payload['sku']} {payload['name']}", ip)
        return product_id
    except pymysql.err.IntegrityError as exc:
        if exc.args and exc.args[0] == 1062:
            raise ValidationError({"sku": "该 SKU 已存在"}) from None
        raise


def update_product(user: dict[str, Any], product_id: int, form: dict, ip: str | None = None) -> None:
    _require_admin(user)
    existing = db.fetch_one("SELECT * FROM products WHERE id = %s", (product_id,))
    if not existing:
        raise NotFound("商品不存在")
    payload = validate_payload(form, product_id=product_id)
    vector = get_embedder().encode_one(product_text(payload["name"], payload["description"]))
    literal = vector_literal(vector)
    image_url = existing.get("image_url") or _default_image(payload["sku"])
    try:
        with db.transaction() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE products
                    SET sku = %s, name = %s, category_id = %s, supplier_id = %s,
                        price = %s, cost_price = %s, safety_stock = %s, unit = %s,
                        description = %s, image_url = %s, status = %s, embedding = %s
                    WHERE id = %s
                    """,
                    (
                        payload["sku"], payload["name"], payload["category_id"], payload["supplier_id"],
                        payload["price"], payload["cost_price"], payload["safety_stock"], payload["unit"],
                        payload["description"], image_url, payload["status"], literal, product_id,
                    ),
                )
                audit.write(conn, user, "PRODUCT_UPDATE", "product", product_id,
                            f"更新商品 {payload['sku']} {payload['name']}，并重建语义向量", ip)
    except pymysql.err.IntegrityError as exc:
        if exc.args and exc.args[0] == 1062:
            raise ValidationError({"sku": "该 SKU 已被其他商品使用"}) from None
        raise


def soft_delete(user: dict[str, Any], product_id: int, ip: str | None = None) -> None:
    _require_admin(user)
    with db.transaction() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, sku, name, stock, status FROM products WHERE id = %s FOR UPDATE", (product_id,))
            product = cur.fetchone()
            if not product:
                raise NotFound("商品不存在")
            if product["stock"] > 0:
                raise Conflict("该商品仍有库存，请先完成出库或库存处理后再下架")
            if product["status"] == "off_sale":
                raise Conflict("该商品已经下架")
            cur.execute("UPDATE products SET status = 'off_sale' WHERE id = %s", (product_id,))
            audit.write(conn, user, "PRODUCT_OFF_SALE", "product", product_id,
                        f"下架商品 {product['sku']} {product['name']}；语义检索按 status 过滤，立即不可见", ip)


def similar_products(product_id: int, limit: int = 4) -> list[dict]:
    product = db.fetch_one("SELECT id, name, embedding FROM products WHERE id = %s", (product_id,))
    if not product:
        return []
    if product.get("embedding"):
        literal = product["embedding"]
        rows = db.fetch_all(
            """
            SELECT p.id, p.sku, p.name, p.price, p.stock, p.unit, p.image_url, p.status,
                   c.name AS category_name,
                   l2_distance(p.embedding, %s) AS distance
            FROM products p
            JOIN categories c ON c.id = p.category_id
            WHERE p.id <> %s AND p.status = 'on_sale' AND p.embedding IS NOT NULL
            ORDER BY distance
            LIMIT %s
            """,
            (literal, product_id, limit),
        )
    else:
        rows = db.fetch_all(
            """
            SELECT p.id, p.sku, p.name, p.price, p.stock, p.unit, p.image_url, p.status,
                   c.name AS category_name, NULL AS distance
            FROM products p
            JOIN categories c ON c.id = p.category_id
            WHERE p.id <> %s AND p.status = 'on_sale'
              AND p.category_id = (SELECT category_id FROM products WHERE id = %s)
            LIMIT %s
            """,
            (product_id, product_id, limit),
        )
    for row in rows:
        row["similarity"] = similarity_from_l2(row.get("distance"))
    return rows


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


def image_exists(sku: str) -> bool:
    return (Path(config.PRODUCT_IMAGE_DIR) / f"{sku}.svg").exists()
