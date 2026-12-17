"""06_paraphrase_query_test.py — Original / Colloquial / Semantic Rewrite 鲁棒性。"""
from __future__ import annotations

import pyseekdb

from common import (
    COLLECTION_NAME, DATA_DIR, DATABASE_NAME, DB_DIR, OUTPUT_DIR,
    encode, ensure_dirs, load_json, metrics_for, query_collection, save_json,
)
from paraphrases import PARAPHRASES

ensure_dirs()
queries = load_json(DATA_DIR / "semantic_queries.json")
qrels = load_json(DATA_DIR / "semantic_qrels.json")

variants = ("original", "colloquial", "semantic_rewrite")
tests = []
for query in queries:
    tests.append({"base_query_id": query["id"], "variant": "original", "text": query["text"]})
    tests.append({"base_query_id": query["id"], "variant": "colloquial",
                  "text": PARAPHRASES[query["id"]]["colloquial"]})
    tests.append({"base_query_id": query["id"], "variant": "semantic_rewrite",
                  "text": PARAPHRASES[query["id"]]["semantic_rewrite"]})
assert len(tests) == 60

print("=" * 72)
print("实验3：Query 改写鲁棒性（60 次检索）")
print("=" * 72)
vectors = encode([row["text"] for row in tests], query=True)
client = pyseekdb.Client(path=str(DB_DIR), database=DATABASE_NAME)
collection = client.get_collection(name=COLLECTION_NAME, embedding_function=None)

ks = (1, 3, 5, 10)
stats = {variant: {"n": 0, "r": {k: 0.0 for k in ks}, "h": {k: 0.0 for k in ks}, "rr": 0.0}
         for variant in variants}
per_query = []
for index, test in enumerate(tests):
    gold = set(qrels[test["base_query_id"]]["relevant_ids"])
    result = query_collection(collection, vectors[index], n_results=10)
    ids = result["ids"][0]
    metrics, first, rr = metrics_for(ids, gold)
    stats[test["variant"]]["n"] += 1
    stats[test["variant"]]["rr"] += rr
    for k in ks:
        stats[test["variant"]]["r"][k] += metrics[f"recall_at_{k}"]
        stats[test["variant"]]["h"][k] += metrics[f"hit_at_{k}"]
    if test["variant"] == "semantic_rewrite":
        print(f"{test['base_query_id']} | GoldRanks={str([r for r, pid in enumerate(ids, 1) if pid in gold]):12s} "
              f"| R@5={metrics['recall_at_5']:.2f} | RR={rr:.3f}")
    per_query.append({
        **test,
        "query_text": test["text"],
        "gold_ids": sorted(gold),
        "gold_ranks": [r for r, pid in enumerate(ids, 1) if pid in gold],
        "first_gold_rank": first,
        "reciprocal_rank_at_10": rr,
        "metrics": {**metrics, "reciprocal_rank_at_10": rr},
        "top10_ids": ids,
    })

variant_metrics = {}
for variant in variants:
    state = stats[variant]
    metrics = {}
    for k in ks:
        metrics[f"recall_at_{k}"] = state["r"][k] / state["n"]
        metrics[f"hit_at_{k}"] = state["h"][k] / state["n"]
    metrics["mrr_at_10"] = state["rr"] / state["n"]
    variant_metrics[variant] = metrics

print("\n各改写形式指标：")
for variant in variants:
    print(variant, {key: round(value, 4) for key, value in variant_metrics[variant].items()})
failures = [row for row in per_query if row["variant"] == "semantic_rewrite" and row["metrics"]["recall_at_5"] < 1]
print("Semantic Rewrite 中 Recall@5 未找全 Gold 的 Query：", [row["base_query_id"] for row in failures])

save_json(OUTPUT_DIR / "paraphrase_query_evaluation.json", {
    "variant_metrics": variant_metrics,
    "semantic_rewrite_failures": failures,
    "per_query_results": per_query,
})
