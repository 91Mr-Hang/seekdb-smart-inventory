"""04_single_semantic_query.py — 用 q001 执行第一次 Top-10 检索。"""
from __future__ import annotations

import time

import pyseekdb

from common import (
    COLLECTION_NAME, DATA_DIR, DATABASE_NAME, DB_DIR, OUTPUT_DIR,
    encode_one, ensure_dirs, fmt_cos, load_json, metrics_for, print_metrics, query_collection, save_json,
)

ensure_dirs()
queries = load_json(DATA_DIR / "semantic_queries.json")
qrels = load_json(DATA_DIR / "semantic_qrels.json")
corpus = load_json(DATA_DIR / "semantic_corpus.json")
corpus_by_id = {row["id"]: row for row in corpus}

qid = "q001"
query = next(row for row in queries if row["id"] == qid)
gold = set(qrels[qid]["relevant_ids"])
query_vector = encode_one(query["text"], query=True)

client = pyseekdb.Client(path=str(DB_DIR), database=DATABASE_NAME)
collection = client.get_collection(name=COLLECTION_NAME, embedding_function=None)
started = time.perf_counter()
result = query_collection(collection, query_vector, n_results=10)
elapsed = time.perf_counter() - started

ids = result["ids"][0]
documents = result["documents"][0]
metadatas = result["metadatas"][0]
distances = result["distances"][0]

print("=" * 72)
print("实验3：单条 Query 的 SeekDB Top-10")
print("=" * 72)
print("Query：", query["text"])
print(f"SeekDB 查询耗时：{elapsed * 1000:.2f} ms")
print("Gold IDs：", sorted(gold))
print("")
gold_ranks = []
for rank, (pid, text, meta, distance) in enumerate(zip(ids, documents, metadatas, distances), start=1):
    is_gold = pid in gold
    if is_gold:
        gold_ranks.append(rank)
    print(f"Rank {rank:2d} | {pid} | Gold={str(is_gold):5s} | Role={meta['role']:<16s} "
          f"| L2={float(distance):.6f} | Cos≈{fmt_cos(float(distance))}")
    print("        ", text)

metrics, first, rr = metrics_for(ids, gold)
print("")
print("Gold 实际排名：", gold_ranks)
print_metrics("q001", metrics, first, rr)
hard_negative_id = next(row["id"] for row in corpus if row["source_query_id"] == qid and row["role"] == "hard_negative")
hard_rank = ids.index(hard_negative_id) + 1 if hard_negative_id in ids else None
print("Hard Negative Rank：", hard_rank)

save_json(OUTPUT_DIR / "04_single_query.json", {
    "query_id": qid,
    "query_text": query["text"],
    "gold_ids": sorted(gold),
    "gold_ranks": gold_ranks,
    "hard_negative_id": hard_negative_id,
    "hard_negative_rank": hard_rank,
    "latency_ms": round(elapsed * 1000, 3),
    "top10": [
        {"rank": rank, "id": pid, "text": text, "role": meta["role"],
         "l2": float(distance), "cosine": float(1 - float(distance) ** 2 / 2)}
        for rank, (pid, text, meta, distance) in enumerate(zip(ids, documents, metadatas, distances), start=1)
    ],
    "metrics": {**metrics, "reciprocal_rank": rr},
})
