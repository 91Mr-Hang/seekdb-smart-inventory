"""Flask application factory for 智汇仓."""
from __future__ import annotations

import logging
from decimal import Decimal, InvalidOperation

import pymysql
from flask import Flask, g, jsonify, render_template, request, session

import config
import db
from embeddings import EmbeddingUnavailable
from errors import BusinessError
from security import csrf_token

logger = logging.getLogger(__name__)


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config.from_mapping(
        SECRET_KEY=config.SECRET_KEY,
        DB_DIR=str(config.DB_DIR),
        DB_NAME=config.DB_NAME,
        APP_NAME=config.APP_NAME,
        APP_SUBTITLE=config.APP_SUBTITLE,
        APP_VERSION=config.APP_VERSION,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        MAX_CONTENT_LENGTH=4 * 1024 * 1024,
    )
    if test_config:
        app.config.update(test_config)

    try:
        db.ensure_runtime(app.config.get("DB_DIR"))
        app.config["DB_READY"] = db.ping()
    except Exception as exc:  # pragma: no cover - setup page path
        logger.exception("SeekDB runtime not available: %s", exc)
        app.config["DB_READY"] = False
        app.config["DB_ERROR"] = str(exc)
    else:
        if not app.config["DB_READY"]:
            app.config["DB_ERROR"] = "数据库尚未初始化或无法连接。"

    from .routes import bp

    app.register_blueprint(bp)

    @app.before_request
    def load_user_and_validate_csrf():
        user_id = session.get("user_id")
        g.user = None
        if user_id:
            try:
                user = db.fetch_one(
                    "SELECT id, username, display_name, role, is_active FROM users WHERE id = %s",
                    (user_id,),
                )
            except Exception:
                user = None
            if user and int(user.get("is_active") or 0) == 1:
                g.user = user
            else:
                session.clear()
                g.user = None
        # CSRF is checked after the session is loaded and before the view runs.
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            from security import validate_csrf
            validate_csrf()

    @app.before_request
    def check_database_ready():
        if request.endpoint in {"static", "healthz"}:
            return None
        if not app.config.get("DB_READY"):
            # Allow recovery after running init_db.py without restarting Flask.
            if db.ping():
                app.config["DB_READY"] = True
                return None
            return render_template(
                "setup.html",
                error=app.config.get("DB_ERROR", "数据库未初始化"),
            ), 503
        return None

    @app.context_processor
    def inject_layout():
        endpoint = request.endpoint or ""
        name = endpoint.split(".")[-1] if endpoint else ""
        section = {
            "product_list": "products", "product_new": "products",
            "product_edit": "products", "product_detail": "products",
            "supplier_list": "suppliers", "supplier_new": "suppliers",
            "supplier_edit": "suppliers",
            "inbound_list": "inbound", "inbound_new": "inbound", "inbound_detail": "inbound",
            "audit_log": "audit",
        }.get(name, name)
        return {
            "current_user": g.get("user"),
            "app_name": app.config["APP_NAME"],
            "app_subtitle": app.config["APP_SUBTITLE"],
            "app_version": app.config["APP_VERSION"],
            "csrf_token": csrf_token,
            "role_labels": config.ROLE_LABELS,
            "active_section": section,
        }

    @app.template_filter("money")
    def money(value):
        if value is None or value == "":
            return "—"
        try:
            return f"{Decimal(str(value)):,.2f}"
        except (InvalidOperation, ValueError):
            return str(value)

    @app.template_filter("num")
    def num(value):
        try:
            return f"{int(value):,}"
        except (TypeError, ValueError):
            return value

    @app.template_filter("dt")
    def dt(value, fmt="%Y-%m-%d %H:%M"):
        if not value:
            return "—"
        return value.strftime(fmt) if hasattr(value, "strftime") else str(value)

    @app.template_filter("date")
    def date_only(value):
        if not value:
            return "—"
        return value.strftime("%Y-%m-%d") if hasattr(value, "strftime") else str(value)[:10]

    @app.template_filter("initials")
    def initials(value):
        text = str(value or "?").strip()
        return text[:1] if text else "?"

    @app.template_filter("role_label")
    def role_label(value):
        return config.ROLE_LABELS.get(value, value or "—")

    @app.template_filter("stock_tone")
    def stock_tone(value):
        return {"normal": "success", "low": "warning", "out": "danger"}.get(value, "neutral")

    @app.errorhandler(BusinessError)
    def handle_business_error(exc: BusinessError):
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": exc.message, "code": exc.code}), exc.status
        return render_template("error.html", status=exc.status, message=exc.message, detail=None), exc.status

    @app.errorhandler(EmbeddingUnavailable)
    def handle_embedding_error(exc: EmbeddingUnavailable):
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": str(exc)}), 503
        return render_template(
            "error.html", status=503,
            message="语义向量服务暂不可用，请先准备 BGE 模型后重试。",
            detail=str(exc),
        ), 503

    @app.errorhandler(pymysql.MySQLError)
    def handle_db_error(exc: pymysql.MySQLError):
        logger.exception("Database error: %s", exc)
        message = "数据库操作失败，事务已回滚，请稍后重试。"
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": message}), 500
        return render_template("error.html", status=500, message=message, detail=None), 500

    @app.errorhandler(400)
    def bad_request(exc):
        message = getattr(exc, "description", "请求参数不正确") or "请求参数不正确"
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": message}), 400
        return render_template("error.html", status=400, message=message, detail=None), 400

    @app.errorhandler(403)
    def forbidden(_exc):
        message = "当前账号没有执行该操作的权限。"
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": message}), 403
        return render_template("error.html", status=403, message=message, detail=None), 403

    @app.errorhandler(405)
    def method_not_allowed(_exc):
        message = "该请求方法不被允许。"
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": message}), 405
        return render_template("error.html", status=405, message=message, detail=None), 405

    @app.errorhandler(404)
    def not_found(_exc):
        message = "页面或数据不存在。"
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": message}), 404
        return render_template("error.html", status=404, message=message, detail=None), 404

    @app.errorhandler(Exception)
    def unhandled_error(exc):
        logger.exception("Unhandled error: %s", exc)
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": "服务器内部错误"}), 500
        return render_template("error.html", status=500, message="服务器内部错误，请稍后重试。", detail=None), 500

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        return response

    @app.route("/healthz")
    def healthz():
        ok = db.ping()
        return jsonify({"ok": ok, "db": app.config.get("DB_NAME", config.DB_NAME)}), (200 if ok else 503)

    return app
