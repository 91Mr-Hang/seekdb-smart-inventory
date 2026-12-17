"""Application configuration for 智汇仓."""
from __future__ import annotations

import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"
INSTANCE_DIR.mkdir(parents=True, exist_ok=True)

DB_NAME = os.getenv("SMART_INV_DB_NAME", "smart_inventory")
DB_DIR = Path(os.getenv("SMART_INV_DB_DIR", INSTANCE_DIR / "seekdb_data")).resolve()
MODEL_DIR = Path(os.getenv("SMART_INV_MODEL_DIR", BASE_DIR / "models" / "bge-small-zh-v1.5")).resolve()
SQL_DIR = BASE_DIR / "sql"
PRODUCT_IMAGE_DIR = BASE_DIR / "app" / "static" / "products"


def _load_secret_key() -> str:
    env_key = os.getenv("SMART_INV_SECRET_KEY")
    if env_key:
        return env_key
    key_file = INSTANCE_DIR / "secret_key"
    if key_file.exists():
        value = key_file.read_text(encoding="utf-8").strip()
        if value:
            return value
    value = secrets.token_urlsafe(48)
    key_file.write_text(value, encoding="utf-8")
    return value


SECRET_KEY = _load_secret_key()

APP_NAME = "智汇仓"
APP_SUBTITLE = "商品与库存管理系统"
APP_VERSION = "1.0.0"

# Demo accounts are also created by sql/seed.sql.  Change passwords before any
# real deployment; these values are intentionally visible for course grading.
DEMO_ACCOUNTS = [
    {"username": "admin", "password": "Admin@123", "role": "管理员", "name": "周明"},
    {"username": "operator", "password": "Oper@123", "role": "仓库操作员", "name": "李倩"},
    {"username": "viewer", "password": "View@123", "role": "查询用户", "name": "陈晨"},
]

ROLE_LABELS = {"admin": "管理员", "operator": "仓库操作员", "viewer": "查询用户"}
ROLE_BADGES = {"admin": "brand", "operator": "info", "viewer": "neutral"}
