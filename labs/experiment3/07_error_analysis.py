"""07_error_analysis.py — 分析改写后 Top-1 错误与未找全 Gold 的案例。"""
from __future__ import annotations

from collections import Counter

from common import DATA_DIR, OUTPUT_DIR, ensure_dirs, load_json, save_json

ensure_dirs()
evaluation = load_json(OUTPUT_DIR / "paraphrase_query_evaluation.json")
corpus = load_json(DATA_DIR / "semantic_corpus.json")
queries = load_json(DATA_DIR / "semantic_queries.json")
corpus_by_id = {row["id"]: row for row in corpus}
query_by_id = {row["id"]: row for row in queries}
by_query: dict[str, dict[str, dict]] = {}
for row in evaluation["per_query_results"]:
    by_query.setdefault(row["base_query_id"], {})[row["variant"]] = row
hard_negative = {row["source_query_id"]: row["id"] for row in corpus if row["role"] == "hard_negative"}

print("=" * 72)
print("实验3：Query 改写错误分析")
print("=" * 72)
misses = []
for qid in sorted(query_by_id):
    row = by_query[qid]["semantic_rewrite"]
    gold = set(row["gold_ids"])
    top1 = row["top10_ids"][0]
    if top1 not in gold:
        passage = corpus_by_id[top1]
        misses.append({
            "query_id": qid,
            "original_query": query_by_id[qid]["text"],
            "rewrite_query": row["query_text"],
            "gold_ranks": row["gold_ranks"],
            "top1_id": top1,
            "top1_text": passage["text"],
            "top1_role": passage["role"],
            "top1_source_query_id": passage["source_query_id"],
            "is_own_hard_negative": top1 == hard_negative[qid],
        })
        print(f"\n{qid} GoldRanks={row['gold_ranks']}")
        print("错误 Top-1：", top1, passage["role"], passage["text"])

semantic_r3_incomplete = [
    {"query_id": qid, "gold_ranks": by_query[qid]["semantic_rewrite"]["gold_ranks"]}
    for qid in sorted(query_by_id)
    if by_query[qid]["semantic_rewrite"]["metrics"]["recall_at_3"] < 1
]
colloquial_r5_incomplete = [
    {"query_id": qid, "gold_ranks": by_query[qid]["colloquial"]["gold_ranks"]}
    for qid in sorted(query_by_id)
    if by_query[qid]["colloquial"]["metrics"]["recall_at_5"] < 1
]
roles = Counter(row["top1_role"] for row in misses)

print("\nSemantic Rewrite Top-1 错误：", len(misses))
print("Semantic Rewrite Top-3 未找全 Gold：", len(semantic_r3_incomplete), semantic_r3_incomplete)
print("Colloquial Top-5 未找全 Gold：", len(colloquial_r5_incomplete), colloquial_r5_incomplete)
print("错误 Top-1 的 role 分布：", dict(roles))

save_json(OUTPUT_DIR / "semantic_error_analysis.json", {
    "summary": {
        "semantic_top1_miss_count": len(misses),
        "semantic_recall3_incomplete_count": len(semantic_r3_incomplete),
        "colloquial_recall5_incomplete_count": len(colloquial_r5_incomplete),
    },
    "semantic_top1_misses": misses,
    "semantic_recall3_incomplete": semantic_r3_incomplete,
    "colloquial_recall5_incomplete": colloquial_r5_incomplete,
    "semantic_top1_role_counts": dict(roles),
})
