"""HTTP routes for 智汇仓."""
from __future__ import annotations

import json
from decimal import Decimal

from flask import (
    Blueprint, Response, flash, g, jsonify, redirect, render_template, request, session, url_for,
)

import config
import db
from errors import BusinessError, Conflict, NotFound, ValidationError
from security import (
    admin_required, login_required, safe_next_url, staff_required, verify_password,
)
from services import audit as audit_service
from services import inventory as inventory_service
from services import products as product_service
from services import reports as report_service
from services import search as search_service
from services import suppliers as supplier_service

bp = Blueprint("main", __name__)


def _ip() -> str | None:
    return request.remote_addr


def _safe_page(value: str | None) -> int:
    try:
        return max(1, int(value or 1))
    except (TypeError, ValueError):
        return 1


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------
@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.get("user"):
        return redirect(url_for("main.dashboard"))
    next_url = safe_next_url(request.args.get("next") or request.form.get("next"))
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        user = db.fetch_one(
            "SELECT id, username, password_hash, display_name, role, is_active FROM users WHERE username = %s",
            (username,),
        )
        if not user or not verify_password(password, user["password_hash"]):
            audit_service.write_standalone(
                None, "LOGIN_FAILED", "user", user["id"] if user else None,
                f"登录失败，用户名：{username}", _ip(),
            )
            flash("用户名或密码不正确。", "error")
            return render_template(
                "login.html", demo_accounts=config.DEMO_ACCOUNTS, username=username,
                next_url=next_url or "",
            ), 401
        if int(user.get("is_active") or 0) != 1:
            flash("该账号已被停用，请联系管理员。", "error")
            return render_template(
                "login.html", demo_accounts=config.DEMO_ACCOUNTS, username=username,
                next_url=next_url or "",
            ), 403
        session.clear()
        session["user_id"] = user["id"]
        session.permanent = False
        audit_service.write_standalone(
            user, "LOGIN", "user", user["id"], "登录系统", _ip(),
        )
        flash(f"欢迎回来，{user['display_name']}。", "success")
        return redirect(next_url or url_for("main.dashboard"))
    return render_template(
        "login.html", demo_accounts=config.DEMO_ACCOUNTS, username="", next_url=next_url or "",
    )


@bp.post("/logout")
@login_required
def logout():
    audit_service.write_standalone(g.user, "LOGOUT", "user", g.user["id"], "退出系统", _ip())
    session.clear()
    flash("你已安全退出。", "success")
    return redirect(url_for("main.login"))


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
@bp.get("/")
@login_required
def dashboard():
    return render_template("dashboard.html", data=report_service.dashboard(g.user))


# ---------------------------------------------------------------------------
# Products
# ---------------------------------------------------------------------------
@bp.get("/products")
@login_required
def product_list():
    result = product_service.list_products(g.user, request.args.to_dict())
    return render_template(
        "products/list.html",
        result=result,
        categories=product_service.categories(),
        suppliers=product_service.all_suppliers(),
    )


@bp.get("/products/<int:product_id>")
@login_required
def product_detail(product_id: int):
    product = product_service.get_product(g.user, product_id)
    similar = product_service.similar_products(product_id, 4)
    movements = []
    if g.user["role"] in {"admin", "operator"}:
        movements = db.fetch_all(
            """
            SELECT m.id, m.movement_type, m.quantity, m.before_stock, m.after_stock,
                   m.unit_price, m.order_no, m.remark, m.created_at,
                   u.display_name AS operator_name
            FROM stock_movements m
            LEFT JOIN users u ON u.id = m.operator_id
            WHERE m.product_id = %s
            ORDER BY m.created_at DESC, m.id DESC
            LIMIT 10
            """,
            (product_id,),
        )
    return render_template(
        "products/detail.html", product=product, similar=similar, movements=movements,
    )


@bp.route("/products/new", methods=["GET", "POST"])
@admin_required
def product_new():
    options = product_service.get_form_data()
    if request.method == "POST":
        try:
            product_id = product_service.create_product(g.user, request.form, _ip())
            flash("商品已创建，语义向量已同步写入 SeekDB。", "success")
            return redirect(url_for("main.product_detail", product_id=product_id))
        except ValidationError as exc:
            flash(exc.message, "error")
            return render_template(
                "products/form.html", mode="new", form=request.form, errors=exc.errors,
                **options,
            ), exc.status
    return render_template(
        "products/form.html", mode="new", form={}, errors={}, **options,
    )


@bp.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
@admin_required
def product_edit(product_id: int):
    options = product_service.get_form_data(product_id)
    product = options.pop("product")
    if request.method == "POST":
        try:
            product_service.update_product(g.user, product_id, request.form, _ip())
            flash("商品已更新，语义向量已重新生成。", "success")
            return redirect(url_for("main.product_detail", product_id=product_id))
        except ValidationError as exc:
            flash(exc.message, "error")
            return render_template(
                "products/form.html", mode="edit", product=product, form=request.form,
                errors=exc.errors, **options,
            ), exc.status
    return render_template(
        "products/form.html", mode="edit", product=product, form=product, errors={}, **options,
    )


@bp.post("/products/<int:product_id>/delete")
@admin_required
def product_delete(product_id: int):
    try:
        product_service.soft_delete(g.user, product_id, _ip())
        flash("商品已下架；语义检索已按状态过滤，不会再返回该商品。", "success")
    except Conflict as exc:
        flash(exc.message, "error")
    return redirect(url_for("main.product_detail", product_id=product_id))


# ---------------------------------------------------------------------------
# Suppliers
# ---------------------------------------------------------------------------
@bp.get("/suppliers")
@staff_required
def supplier_list():
    filters = request.args.to_dict()
    return render_template("suppliers/list.html", suppliers=supplier_service.list_suppliers(filters), filters=filters)


@bp.route("/suppliers/new", methods=["GET", "POST"])
@admin_required
def supplier_new():
    if request.method == "POST":
        try:
            supplier_id = supplier_service.create_supplier(g.user, request.form, _ip())
            flash("供应商已创建。", "success")
            return redirect(url_for("main.supplier_list"))
        except ValidationError as exc:
            flash(exc.message, "error")
            return render_template(
                "suppliers/form.html", mode="new", form=request.form, errors=exc.errors,
            ), exc.status
    return render_template("suppliers/form.html", mode="new", form={}, errors={})


@bp.route("/suppliers/<int:supplier_id>/edit", methods=["GET", "POST"])
@admin_required
def supplier_edit(supplier_id: int):
    supplier = supplier_service.get_supplier(supplier_id)
    if request.method == "POST":
        try:
            supplier_service.update_supplier(g.user, supplier_id, request.form, _ip())
            flash("供应商已更新。", "success")
            return redirect(url_for("main.supplier_list"))
        except ValidationError as exc:
            flash(exc.message, "error")
            return render_template(
                "suppliers/form.html", mode="edit", supplier=supplier, form=request.form,
                errors=exc.errors,
            ), exc.status
        except Conflict as exc:
            flash(exc.message, "error")
            return render_template(
                "suppliers/form.html", mode="edit", supplier=supplier, form=request.form,
                errors={},
            ), exc.status
    return render_template(
        "suppliers/form.html", mode="edit", supplier=supplier, form=supplier, errors={},
    )


# ---------------------------------------------------------------------------
# Inbound / purchase orders
# ---------------------------------------------------------------------------
@bp.get("/inbound")
@staff_required
def inbound_list():
    status = request.args.get("status") or "all"
    return render_template(
        "inbound/list.html",
        result=inventory_service.list_purchase_orders(status, _safe_page(request.args.get("page"))),
        status=status,
    )


def _po_rows_from_form() -> list[dict]:
    ids = request.form.getlist("product_id")
    quantities = request.form.getlist("quantity")
    costs = request.form.getlist("unit_cost")
    count = max(len(ids), len(quantities), len(costs), 1)
    rows = []
    for index in range(count):
        rows.append({
            "product_id": ids[index] if index < len(ids) else "",
            "quantity": quantities[index] if index < len(quantities) else "",
            "unit_cost": costs[index] if index < len(costs) else "",
        })
    return rows


@bp.route("/inbound/new", methods=["GET", "POST"])
@staff_required
def inbound_new():
    products = db.fetch_all(
        """
        SELECT p.id, p.sku, p.name, p.stock, p.unit, p.cost_price, c.name AS category_name
        FROM products p JOIN categories c ON c.id = p.category_id
        WHERE p.status = 'on_sale'
        ORDER BY c.sort_order, p.name
        """
    )
    suppliers = supplier_service.active_suppliers()
    if request.method == "POST":
        supplier_id = request.form.get("supplier_id") or ""
        remark = (request.form.get("remark") or "").strip()
        rows = _po_rows_from_form()
        items = [
            {"product_id": row["product_id"], "quantity": row["quantity"], "unit_cost": row["unit_cost"]}
            for row in rows if str(row["product_id"]).strip()
        ]
        try:
            try:
                supplier_id_int = int(supplier_id or 0)
            except (TypeError, ValueError):
                raise ValidationError({"supplier_id": "请选择有效的供应商"}) from None
            order_id = inventory_service.create_purchase_order(
                g.user, supplier_id_int, items, remark, _ip(),
            )
            flash("采购单已创建，状态为草稿。确认入库后库存与流水会在同一事务中更新。", "success")
            return redirect(url_for("main.inbound_detail", order_id=order_id))
        except ValidationError as exc:
            flash(exc.message, "error")
            return render_template(
                "inbound/new.html", products=products, suppliers=suppliers, rows=rows,
                supplier_id=supplier_id, remark=remark, error=exc.message,
            ), exc.status
    return render_template(
        "inbound/new.html", products=products, suppliers=suppliers,
        rows=[{"product_id": "", "quantity": "1", "unit_cost": ""}],
        supplier_id="", remark="", error=None,
    )


@bp.get("/inbound/<int:order_id>")
@staff_required
def inbound_detail(order_id: int):
    order = inventory_service.get_purchase_order(order_id)
    return render_template("inbound/detail.html", order=order)


@bp.post("/inbound/<int:order_id>/receive")
@staff_required
def inbound_receive(order_id: int):
    try:
        result = inventory_service.receive_purchase_order(g.user, order_id, _ip())
        flash(
            f"入库成功：{result['order_no']}，共 {result['line_count']} 个商品，"
            f"金额 ¥{result['total']:,.2f}。库存和流水已同时提交。",
            "success",
        )
    except Conflict as exc:
        flash(exc.message, "error")
    return redirect(url_for("main.inbound_detail", order_id=order_id))


@bp.post("/inbound/<int:order_id>/cancel")
@staff_required
def inbound_cancel(order_id: int):
    try:
        inventory_service.cancel_purchase_order(g.user, order_id, _ip())
        flash("采购单已取消。", "success")
    except Conflict as exc:
        flash(exc.message, "error")
    return redirect(url_for("main.inbound_detail", order_id=order_id))


# ---------------------------------------------------------------------------
# Outbound
# ---------------------------------------------------------------------------
@bp.route("/outbound", methods=["GET", "POST"])
@staff_required
def outbound():
    products = db.fetch_all(
        """
        SELECT p.id, p.sku, p.name, p.stock, p.unit, p.price, c.name AS category_name
        FROM products p JOIN categories c ON c.id = p.category_id
        WHERE p.status = 'on_sale'
        ORDER BY p.stock ASC, p.name
        """
    )
    recent = db.fetch_all(
        """
        SELECT m.id, m.order_no, m.quantity, m.before_stock, m.after_stock,
               m.created_at, p.sku, p.name, p.unit, u.display_name AS operator_name
        FROM stock_movements m
        JOIN products p ON p.id = m.product_id
        LEFT JOIN users u ON u.id = m.operator_id
        WHERE m.movement_type = 'out'
        ORDER BY m.created_at DESC, m.id DESC
        LIMIT 8
        """
    )
    form = {"product_id": "", "quantity": "1", "remark": ""}
    if request.method == "POST":
        form = {
            "product_id": request.form.get("product_id") or "",
            "quantity": request.form.get("quantity") or "",
            "remark": (request.form.get("remark") or "").strip(),
        }
        try:
            result = inventory_service.outbound(
                g.user, int(form["product_id"] or 0), int(form["quantity"] or 0), form["remark"], _ip(),
            )
            flash(
                f"出库成功：{result['name']} × {result['quantity']}{result['unit']}，"
                f"库存 {result['before']} → {result['after']}，单号 {result['order_no']}。",
                "success",
            )
            return redirect(url_for("main.movements", q=result["order_no"]))
        except (ValidationError, ValueError) as exc:
            message = exc.message if isinstance(exc, ValidationError) else "请输入有效的商品和数量"
            return render_template(
                "outbound.html", products=products, recent=recent, form=form, error=message,
            ), 400
        except Conflict as exc:
            return render_template(
                "outbound.html", products=products, recent=recent, form=form, error=exc.message,
            ), 409
    return render_template("outbound.html", products=products, recent=recent, form=form, error=None)


@bp.get("/movements")
@staff_required
def movements():
    result = inventory_service.list_movements(request.args.to_dict())
    return render_template("movements.html", result=result)


# ---------------------------------------------------------------------------
# Semantic search
# ---------------------------------------------------------------------------
@bp.get("/search")
@login_required
def search():
    q = (request.args.get("q") or "").strip()
    categories = product_service.categories()
    payload = {
        "q": q,
        "category_id": request.args.get("category_id") or "",
        "max_price": request.args.get("max_price") or "",
        "in_stock": request.args.get("in_stock") == "1",
    }
    results = None
    error = None
    if q:
        try:
            results = search_service.semantic_search(
                g.user, q,
                category_id=int(payload["category_id"]) if payload["category_id"] else None,
                max_price=search_service._parse_price(payload["max_price"]),
                in_stock=payload["in_stock"],
            )
        except ValidationError as exc:
            error = exc.message
        except BusinessError as exc:
            error = exc.message
    return render_template(
        "search.html", q=q, categories=categories, results=results, error=error,
        suggested=search_service.SUGGESTED_QUERIES, form=payload,
    )


@bp.get("/api/search")
@login_required
def api_search():
    q = (request.args.get("q") or "").strip()
    if not q:
        return jsonify({"ok": False, "error": "请输入检索描述"}), 400
    try:
        result = search_service.semantic_search(
            g.user, q,
            category_id=int(request.args.get("category_id")) if request.args.get("category_id") else None,
            max_price=search_service._parse_price(request.args.get("max_price")),
            in_stock=request.args.get("in_stock") == "1",
        )
    except ValidationError as exc:
        return jsonify({"ok": False, "error": exc.message, "fields": exc.errors}), 400
    items = []
    for item in result["rows"]:
        items.append({
            "id": item["id"], "sku": item["sku"], "name": item["name"],
            "price": str(item["price"]), "stock": item["stock"], "unit": item["unit"],
            "category": item["category_name"], "supplier": item["supplier_name"],
            "similarity": item["similarity_pct"], "rank": item["rank"],
            "rank_label": item["rank_label"], "stock_label": item["stock_label"],
            "url": url_for("main.product_detail", product_id=item["id"]),
        })
    return Response(
        json.dumps({
            "ok": True, "query": result["query"], "count": result["count"],
            "latency_ms": result["latency_ms"], "mode_label": result["mode_label"],
            "items": items,
        }, ensure_ascii=False),
        mimetype="application/json",
    )


# ---------------------------------------------------------------------------
# Reports and audit
# ---------------------------------------------------------------------------
@bp.get("/reports")
@staff_required
def reports():
    return render_template("reports.html", data=report_service.report_data(g.user))


@bp.get("/audit")
@admin_required
def audit_log():
    page = _safe_page(request.args.get("page"))
    action = request.args.get("action") or ""
    result = audit_service.list_logs(page=page, action=action or None)
    return render_template("audit.html", result=result, action=action)


@bp.get("/setup")
def setup():
    return render_template(
        "setup.html",
        error="请先在项目目录执行 <code>python init_db.py</code> 初始化数据库。",
    ), 503
