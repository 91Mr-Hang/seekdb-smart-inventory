"""实验0：pyseekdb Collection 基础操作（3 维人工向量）。

运行：
    python labs/lab0_basics.py
输出会写入 docs/lab0_output.txt，便于附在实验报告中。
"""
from __future__ import annotations

import shutil
import sys
import time
from pathlib import Path

import pyseekdb

BASE_DIR = Path(__file__).resolve().parents[1]
LAB_DIR = BASE_DIR / "instance" / "lab0"
OUTPUT = BASE_DIR / "docs" / "lab0_output.txt"


def main() -> int:
    lines: list[str] = []

    def emit(text: str = "") -> None:
        print(text)
        lines.append(text)

    shutil.rmtree(LAB_DIR, ignore_errors=True)
    LAB_DIR.mkdir(parents=True, exist_ok=True)
    admin = pyseekdb.AdminClient(path=str(LAB_DIR))
    admin.create_database("lab0")
    client = pyseekdb.Client(path=str(LAB_DIR), database="lab0")
    collection = client.create_collection(
        name="demo_vectors",
        configuration=pyseekdb.HNSWConfiguration(dimension=3, distance="l2"),
        embedding_function=None,
    )
    emit("=" * 64)
    emit("SeekDB 实验0：Collection 基础操作")
    emit("=" * 64)
    emit(f"Collection 向量维度：{collection.dimension}")
    emit(f"Collection Embedding Function：{collection.embedding_function}")

    collection.add(
        ids=["apple", "banana", "database"],
        documents=["苹果是一种水果", "香蕉是一种水果", "数据库用于存储数据"],
        embeddings=[[1.0, 0.0, 0.0], [0.95, 0.05, 0.0], [0.0, 1.0, 0.0]],
        metadatas=[
            {"category": "fruit", "score": 95},
            {"category": "fruit", "score": 90},
            {"category": "tech", "score": 99},
        ],
    )
    emit(f"初始数据数量：{collection.count()}")
    # HNSW 索引由后台异步构建；课程实验里等待片刻再查询。
    result = None
    for _ in range(20):
        result = collection.query(query_embeddings=[[1.0, 0.0, 0.0]], n_results=3)
        if result.get("ids") and result["ids"][0]:
            break
        time.sleep(0.3)
    emit("")
    emit("查询向量 [1.00, 0.00, 0.00]：")
    for index, item_id in enumerate(result["ids"][0]):
        distance = result["distances"][0][index] if result.get("distances") else "n/a"
        document = result["documents"][0][index] if result.get("documents") else ""
        emit(f"  {index + 1}. {item_id:8s} distance={distance!s:>10} document={document}")

    collection.update(
        ids=["apple"],
        metadatas=[{"category": "fruit", "score": 100}],
    )
    emit("")
    emit("update 后 apple metadata：" + str(collection.get(ids=["apple"])["metadatas"][0]))
    collection.delete(ids=["database"])
    emit("delete database 后数量：" + str(collection.count()))
    emit("最终 ids：" + str(collection.get()["ids"]))
    emit("")
    emit("思考：SeekDB 并不理解“苹果/香蕉”的语义，它只比较向量距离；")
    emit("同一 Collection 的向量必须同维，否则无法计算距离。")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n输出已保存：{OUTPUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
