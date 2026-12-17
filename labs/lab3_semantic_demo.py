"""实验3：中文语义查询在综合系统中的应用。

用 BGE-small-zh-v1.5 生成查询向量，再用 SeekDB 的 L2 距离召回商品。
运行前请先执行 `python init_db.py`。
"""
from __future__ import annotations

import time
from pathlib import Path

import db
from embeddings import get_embedder, similarity_from_l2, vector_literal

BASE_DIR = Path(__file__).resolve().parents[1]
OUTPUT = BASE_DIR / "docs" / "lab3_output.txt"

QUERIES = [
    "适合宿舍使用的便携小台灯",
    "给手机和电脑一起快充的充电头",
    "久坐腰疼，想买个靠垫",
    "清理床单和外套上的头发",
    "冬天在宿舍随时喝热水",
]


def main() -> int:
    db.ensure_runtime()
    embedder = get_embedder()
    lines: list[str] = []
    lines.append("=" * 72)
    lines.append("SeekDB 实验3：中文语义查询在商品库存系统中的应用")
    lines.append("模型：BAAI/bge-small-zh-v1.5（ONNX，CLS pooling + L2 normalize）")
    lines.append("距离：L2；归一化向量上 cosine = 1 - d^2 / 2")
    lines.append("=" * 72)
    for query in QUERIES:
        started = time.perf_counter()
        vector = embedder.encode_one(query, is_query=True)
        rows = db.fetch_all(
            """
            SELECT p.sku, p.name, p.price, p.stock, p.unit,
                   c.name AS category_name,
                   l2_distance(p.embedding, %s) AS distance
            FROM products p
            JOIN categories c ON c.id = p.category_id
            WHERE p.status = 'on_sale' AND p.embedding IS NOT NULL
            ORDER BY distance APPROXIMATE
            LIMIT 5
            """,
            (vector_literal(vector),),
        )
        elapsed = (time.perf_counter() - started) * 1000
        lines.append("")
        lines.append(f"Query：{query}")
        lines.append(f"耗时：{elapsed:.1f} ms（含查询向量编码）")
        for rank, row in enumerate(rows, start=1):
            similarity = similarity_from_l2(row["distance"]) * 100
            lines.append(
                f"  {rank}. {row['sku']:9s} {row['name']}  "
                f"category={row['category_name']} price=¥{row['price']} "
                f"stock={row['stock']}{row['unit']}  "
                f"L2={float(row['distance']):.4f}  cos≈{similarity:.1f}%"
            )
    lines.append("")
    lines.append("说明：相似度是向量余弦的换算值，只用于排序参考，不是概率。")
    lines.append("关键词检索只看字面重合；语义检索能召回“宿舍/床头/不占地方”等同义或场景表达。")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(f"\n输出已保存：{OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
