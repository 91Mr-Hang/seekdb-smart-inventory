"""Create the SeekDB schema, load demo data and build BGE vectors.

Usage:
    python init_db.py            # create/reset the demo database
    python init_db.py --no-embeddings
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import config
import db
from embeddings import get_embedder, product_text, vector_literal


def split_sql(script: str) -> list[str]:
    """Split the small, controlled SQL files into statements.

    Our schema/seed files never contain semicolons inside string literals, so a
    simple split is safe and keeps the loader dependency-free.
    """
    script = script.lstrip("\ufeff")
    lines = []
    for line in script.splitlines():
        if line.strip().startswith("--"):
            continue
        lines.append(line)
    return [part.strip() for part in "\n".join(lines).split(";") if part.strip()]


def execute_script(conn, path: Path) -> int:
    statements = split_sql(path.read_text(encoding="utf-8-sig"))
    with conn.cursor() as cur:
        for statement in statements:
            cur.execute(statement)
    return len(statements)


def _refresh_vector_index(conn) -> str:
    """Best-effort refresh; exact search still works if the async index is warming."""
    try:
        with conn.cursor() as cur:
            cur.execute(
                "CALL DBMS_VECTOR.REFRESH_INDEX('idx_products_vec', 'products', NULL, 10000, 'FAST')"
            )
            try:
                cur.fetchall()
            except Exception:
                pass
        return "refreshed"
    except Exception as exc:  # pragma: no cover - depends on native build
        return f"skipped ({type(exc).__name__}: {exc})"


def _wait_for_ann(conn, sample_vector: str, timeout: float = 15.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id FROM products WHERE embedding IS NOT NULL "
                    "ORDER BY l2_distance(embedding, %s) APPROXIMATE LIMIT 1",
                    (sample_vector,),
                )
                if cur.fetchone():
                    return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


def initialize(
    db_dir: str | Path | None = None,
    *,
    reset: bool = True,
    with_embeddings: bool = True,
    quiet: bool = False,
) -> dict:
    """Initialize the demo database and return a small summary dict."""
    if db_dir is not None:
        config.DB_DIR = Path(db_dir).resolve()
    db.ensure_runtime(str(config.DB_DIR))

    server = db.server_connect()
    try:
        with server.cursor() as cur:
            if reset:
                cur.execute(f"DROP DATABASE IF EXISTS `{config.DB_NAME}`")
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{config.DB_NAME}` DEFAULT CHARACTER SET utf8mb4"
            )
    finally:
        server.close()

    conn = db.connect(database=config.DB_NAME, autocommit=False)
    try:
        schema_count = execute_script(conn, config.SQL_DIR / "schema.sql")
        seed_count = execute_script(conn, config.SQL_DIR / "seed.sql")
        conn.commit()

        counts = {}
        with conn.cursor() as cur:
            for table in ("users", "categories", "suppliers", "products", "purchase_orders",
                          "purchase_order_items", "stock_movements", "search_logs", "audit_logs"):
                cur.execute(f"SELECT COUNT(*) AS n FROM `{table}`")
                counts[table] = int(cur.fetchone()["n"])

        embedding_info = "skipped"
        if with_embeddings:
            with conn.cursor() as cur:
                cur.execute("SELECT id, name, description FROM products ORDER BY id")
                rows = list(cur.fetchall())
            embedder = get_embedder()
            vectors = embedder.encode([product_text(row["name"], row["description"]) for row in rows])
            with conn.cursor() as cur:
                for row, vector in zip(rows, vectors):
                    cur.execute(
                        "UPDATE products SET embedding = %s WHERE id = %s",
                        (vector_literal(vector), row["id"]),
                    )
            conn.commit()
            refresh_result = _refresh_vector_index(conn)
            sample = vector_literal(vectors[0])
            ann_ready = _wait_for_ann(conn, sample)
            embedding_info = (
                f"{len(rows)} vectors; index {refresh_result}; "
                f"ANN {'ready' if ann_ready else 'warming (exact fallback available)'}"
            )

        if not quiet:
            print("=" * 68)
            print("智汇仓数据库初始化完成")
            print(f"数据库目录：{config.DB_DIR}")
            print(f"数据库名称：{config.DB_NAME}")
            print(f"执行语句：schema {schema_count} 条，seed {seed_count} 条")
            print("表记录数：" + ", ".join(f"{k}={v}" for k, v in counts.items()))
            print(f"向量：{embedding_info}")
            print("=" * 68)
        return {"counts": counts, "embedding": embedding_info, "db_dir": str(config.DB_DIR)}
    finally:
        conn.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Initialize the smart_inventory SeekDB database")
    parser.add_argument("--db-dir", default=None, help="SeekDB data directory (default: instance/seekdb_data)")
    parser.add_argument("--no-embeddings", action="store_true", help="Skip BGE vector generation")
    parser.add_argument("--keep", action="store_true", help="Do not drop the existing database first")
    args = parser.parse_args()
    try:
        initialize(args.db_dir, reset=not args.keep, with_embeddings=not args.no_embeddings)
    except Exception as exc:
        print(f"初始化失败：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
