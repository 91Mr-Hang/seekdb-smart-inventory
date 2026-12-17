"""05_evaluate_semantic_retrieval.py — 20 个 Query 的 Recall / Hit / MRR。"""
from __future__ import annotations

import time

import pyseekdb

from common import (
    COLLECTION_NAME, DATA_DIR, DATABASE_NAME, DB_DIR, OUTPUT_DIR,
    encode, ensure_dirs, load_json, metrics_for, query_collection, save_json,
)

ensure_dirs()
queries = load_json(DATA_DIR / "semantic_queries.json")
qrels = load_json(DATA_DIR / "semantic_qrels.json")
corpus = load_json(DATA_DIR / "semantic_corpus.json")
hard_negative = {row["source_query_id"]: row["id"] for row in corpus if row["role"] == "hard_negative"}

print("=" * 72)
print("实验3：20 个 Query 的 SeekDB 语义检索评价")
print("=" * 72)
query_vectors = encode([row["text"] for row in queries], query=True)

client = pyseekdb.Client(path=str(DB_DIR), database=DATABASE_NAME)
collection = client.get_collection(name=COLLECTION_NAME, embedding_function=None)

ks = (1, 3, 5, 10)
recall_sum = {k: 0.0 for k in ks}
hit_sum = {k: 0.0 for k in ks}
rr_sum = 0.0
hard_top10 = 0
hard_ranks: list[int] = []
hard_before_first_gold = 0
per_query = []
started = time.perf_counter()
for index, query in enumerate(queries):
    gold = set(qrels[query["id"]]["relevant_ids"])
    result = query_collection(collection, query_vectors[index], n_results=10)
    ids = result["ids"][0]
    metrics, first, rr = metrics_for(ids, gold)
    rr_sum += rr
    for k in ks:
        recall_sum[k] += metrics[f"recall_at_{k}"]
        hit_sum[k] += metrics[f"hit_at_{k}"]
    hard_id = hard_negative[query["id"]]
    hard_rank = ids.index(hard_id) + 1 if hard_id in ids else None
    if hard_rank:
        hard_top10 += 1
        hard_ranks.append(hard_rank)
        if first is None or hard_rank < first:
            hard_before_first_gold += 1
    print(f"{query['id']} | GoldRanks={str([r for r, pid in enumerate(ids, 1) if pid in gold]):12s} "
          f"| R@5={metrics['recall_at_5']:.2f} | RR={rr:.3f} | HardNegRank={hard_rank}")
    per_query.append({
        "query_id": query["id"],
        "query_text": query["text"],
        "gold_ids": sorted(gold),
        "gold_ranks": [r for r, pid in enumerate(ids, 1) if pid in gold],
        "first_gold_rank": first,
        "hard_negative_id": hard_id,
        "hard_negative_rank": hard_rank,
        "metrics": {**metrics, "reciprocal_rank_at_10": rr},
        "top10_ids": ids,
    })
elapsed = time.perf_counter() - started

overall = {}
for k in ks:
    overall[f"recall_at_{k}"] = recall_sum[k] / len(queries)
    overall[f"hit_at_{k}"] = hit_sum[k] / len(queries)
overall["mrr_at_10"] = rr_sum / len(queries)

print("\n整体指标：")
for key, value in overall.items():
    print(f"  {key}: {value:.4f}")
print(f"Hard Negative 进入 Top-10：{hard_top10}/20")
print(f"Hard Negative 平均排名：{sum(hard_ranks) / len(hard_ranks):.2f}")
print(f"Hard Negative 排在首个 Gold 之前：{hard_before_first_gold}")
print(f"SeekDB 20 次 Top-10 检索总耗时：{elapsed:.6f}s，平均 {elapsed / 20 * 1000:.3f} ms")

save_json(OUTPUT_DIR / "semantic_retrieval_evaluation.json", {
    "overall_metrics": overall,
    "hard_negative_analysis": {
        "top10_count": hard_top10,
        "top10_rate": hard_top10 / len(queries),
        "before_first_gold_count": hard_before_first_gold,
        "average_rank_when_retrieved": sum(hard_ranks) / len(hard_ranks),
    },
    "timing": {
        "seekdb_search_total_seconds": elapsed,
        "seekdb_search_average_seconds": elapsed / len(queries),
    },
    "per_query_results": per_query,
})
