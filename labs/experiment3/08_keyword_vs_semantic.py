"""08_keyword_vs_semantic.py — Character 2/3-gram TF-IDF 词面基线对照。"""
from __future__ import annotations

import math
from collections import Counter

from common import (
    DATA_DIR, OUTPUT_DIR, cosine_dict, ensure_dirs, load_json, ngrams, save_json, vec, vnorm,
)

ensure_dirs()
corpus = load_json(DATA_DIR / "semantic_corpus.json")
qrels = load_json(DATA_DIR / "semantic_qrels.json")
semantic = load_json(OUTPUT_DIR / "paraphrase_query_evaluation.json")

document_tokens = [ngrams(row["text"]) for row in corpus]
df = Counter()
for tokens in document_tokens:
    for token in set(tokens):
        df[token] += 1
N = len(corpus)
idf = {token: math.log((N + 1) / (count + 1)) + 1 for token, count in df.items()}
unseen = math.log(N + 1) + 1
document_vectors = []
document_norms = []
for tokens in document_tokens:
    vector = vec(tokens, idf, unseen)
    document_vectors.append(vector)
    document_norms.append(vnorm(vector))

variants = ("original", "colloquial", "semantic_rewrite")
ks = (1, 3, 5, 10)
stats = {variant: {"n": 0, "r": {k: 0.0 for k in ks}, "h": {k: 0.0 for k in ks}, "rr": 0.0}
         for variant in variants}
lexical_rows = []
for row in semantic["per_query_results"]:
    query_vector = vec(ngrams(row["query_text"]), idf, unseen)
    query_norm = vnorm(query_vector)
    scored = sorted(
        [(corpus[i]["id"], cosine_dict(query_vector, query_norm, document_vectors[i], document_norms[i]))
         for i in range(N)],
        key=lambda item: (-item[1], item[0]),
    )[:10]
    ids = [item[0] for item in scored]
    gold = set(qrels[row["base_query_id"]]["relevant_ids"])
    gold_ranks = [rank for rank, pid in enumerate(ids, 1) if pid in gold]
    first = min(gold_ranks) if gold_ranks else None
    rr = 0.0 if first is None else 1 / first
    state = stats[row["variant"]]
    state["n"] += 1
    state["rr"] += rr
    metrics = {}
    for k in ks:
        recall = len(set(ids[:k]) & gold) / len(gold)
        hit = 1.0 if any(pid in gold for pid in ids[:k]) else 0.0
        state["r"][k] += recall
        state["h"][k] += hit
        metrics[f"recall_at_{k}"] = recall
        metrics[f"hit_at_{k}"] = hit
    lexical_rows.append({
        "base_query_id": row["base_query_id"],
        "variant": row["variant"],
        "query_text": row["query_text"],
        "gold_ids": sorted(gold),
        "gold_ranks": gold_ranks,
        "first_gold_rank": first,
        "reciprocal_rank_at_10": rr,
        "metrics": metrics,
        "top10_ids": ids,
        "top10_scores": [item[1] for item in scored],
    })

lexical_metrics = {}
for variant in variants:
    state = stats[variant]
    lexical_metrics[variant] = {}
    for k in ks:
        lexical_metrics[variant][f"recall_at_{k}"] = state["r"][k] / state["n"]
        lexical_metrics[variant][f"hit_at_{k}"] = state["h"][k] / state["n"]
    lexical_metrics[variant]["mrr_at_10"] = state["rr"] / state["n"]

semantic_index = {(row["base_query_id"], row["variant"]): row for row in semantic["per_query_results"]}
lexical_index = {(row["base_query_id"], row["variant"]): row for row in lexical_rows}
semantic_better = lexical_better = same = 0
semantic_only_top1 = lexical_only_top1 = 0
for key in semantic_index:
    semantic_rank = semantic_index[key]["first_gold_rank"] or 11
    lexical_rank = lexical_index[key]["first_gold_rank"] or 11
    if semantic_rank < lexical_rank:
        semantic_better += 1
    elif lexical_rank < semantic_rank:
        lexical_better += 1
    else:
        same += 1
    gold = set(semantic_index[key]["gold_ids"])
    semantic_hit = semantic_index[key]["top10_ids"][0] in gold
    lexical_hit = lexical_index[key]["top10_ids"][0] in gold
    semantic_only_top1 += int(semantic_hit and not lexical_hit)
    lexical_only_top1 += int(lexical_hit and not semantic_hit)

print("=" * 72)
print("实验3：词面 TF-IDF 基线 vs Semantic Search")
print("=" * 72)
for variant in variants:
    print(variant)
    print("  Lexical :", {key: round(value, 4) for key, value in lexical_metrics[variant].items()})
    print("  Semantic:", {key: round(value, 4) for key, value in semantic["variant_metrics"][variant].items()})
print("\n第一个 Gold 排名比较：")
print("  Semantic 更好：", semantic_better)
print("  Lexical 更好：", lexical_better)
print("  相同：", same)
print("  Semantic 独有 Top-1 成功：", semantic_only_top1)
print("  Lexical 独有 Top-1 成功：", lexical_only_top1)

save_json(OUTPUT_DIR / "keyword_vs_semantic_evaluation.json", {
    "lexical_variant_metrics": lexical_metrics,
    "semantic_variant_metrics": semantic["variant_metrics"],
    "comparison": {
        "semantic_better_first_gold_rank_count": semantic_better,
        "lexical_better_first_gold_rank_count": lexical_better,
        "same_first_gold_rank_count": same,
        "semantic_top1_only_success_count": semantic_only_top1,
        "lexical_top1_only_success_count": lexical_only_top1,
    },
    "lexical_per_query_results": lexical_rows,
})
