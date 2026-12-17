"""SeekDB runtime and MySQL-protocol connection helpers.

The application uses one embedded SeekDB runtime per process.  The runtime
exposes a verified loopback MySQL endpoint; PyMySQL then gives us ordinary
DB-API connections, DictCursor, server-side parameter binding and real
transactions.  This is deliberately *SQL first*: relational tables are the
source of truth and the vector column is part of the same database.
"""
from __future__ import annotations

import logging
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

import pymysql
from pymysql.cursors import DictCursor

import config

logger = logging.getLogger(__name__)

_runtime_lock = threading.RLock()
_instance: Any = None
_options: dict[str, Any] | None = None
_opened_dir: str | None = None


class DatabaseUnavailable(RuntimeError):
    pass


def ensure_runtime(db_dir: str | None = None) -> Any:
    """Open the embedded seekdb runtime once and cache its connection options."""
    global _instance, _options, _opened_dir
    target = str(Path(db_dir).resolve() if db_dir else config.DB_DIR)
    with _runtime_lock:
        if _instance is not None and _opened_dir == target:
            return _instance
        if _instance is not None and _opened_dir != target:
            close_runtime()
        try:
            import pylibseekdb as seekdb  # imported lazily for a friendly error
        except ImportError as exc:  # pragma: no cover - dependency issue
            raise DatabaseUnavailable(
                "未安装 pylibseekdb。请使用 Python 3.12 执行 "
                "`pip install -r requirements.txt`。"
            ) from exc
        config.Path(target).mkdir(parents=True, exist_ok=True)
        try:
            _instance = seekdb.open(db_dir=target)
        except Exception as exc:  # pragma: no cover - environment specific
            message = str(exc)
            if "initialized twice" in message:
                # Another import in the same process already opened the runtime.
                _instance = _instance or seekdb
            else:
                raise DatabaseUnavailable(f"无法启动 SeekDB 嵌入式实例：{message}") from exc
        _opened_dir = target
        _options = dict(_instance.connection_options())
        logger.info("SeekDB runtime opened at %s (%s)", target, _options)
        return _instance


def close_runtime() -> None:
    global _instance, _options, _opened_dir
    with _runtime_lock:
        if _instance is not None:
            try:  # pylint: disable=broad-except
                _instance.close()
            except Exception:  # pragma: no cover - best effort
                logger.exception("Failed to close SeekDB runtime")
        _instance = None
        _options = None
        _opened_dir = None


def connection_options() -> dict[str, Any]:
    ensure_runtime()
    assert _options is not None
    return dict(_options)


def connect(*, autocommit: bool = False, database: str | None = None) -> pymysql.Connection:
    options = connection_options()
    return pymysql.connect(
        database=database or config.DB_NAME,
        user=options.get("user", "root"),
        password=options.get("password", ""),
        host=options.get("host", "127.0.0.1"),
        port=int(options["port"]),
        charset="utf8mb4",
        autocommit=autocommit,
        cursorclass=DictCursor,
        connect_timeout=8,
        read_timeout=30,
        write_timeout=30,
    )


def server_connect() -> pymysql.Connection:
    """Connection without selecting the application database (for DDL)."""
    return connect(autocommit=True, database="information_schema")


@contextmanager
def transaction() -> Iterator[pymysql.Connection]:
    conn = connect(autocommit=False)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def fetch_all(sql: str, params: tuple | list | None = None) -> list[dict[str, Any]]:
    conn = connect(autocommit=True)
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params or ())
            return list(cur.fetchall())
    finally:
        conn.close()


def fetch_one(sql: str, params: tuple | list | None = None) -> dict[str, Any] | None:
    rows = fetch_all(sql, params)
    return rows[0] if rows else None


def execute(sql: str, params: tuple | list | None = None) -> int:
    conn = connect(autocommit=True)
    try:
        with conn.cursor() as cur:
            return cur.execute(sql, params or ())
    finally:
        conn.close()


def ping() -> bool:
    try:
        row = fetch_one("SELECT 1 AS ok")
        return bool(row and row.get("ok") == 1)
    except Exception:
        return False
