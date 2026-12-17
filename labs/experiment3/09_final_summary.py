"""09_final_summary.py — 汇总 05–08 的结果，生成 JSON / Markdown。"""
from __future__ import annotations

from common import OUTPUT_DIR, ensure_dirs, load_json, save_json

ensure_dirs()
original = load_json(OUTPUT_DIR / "semantic_retrieval_evaluation.json")
paraphrase = load_json(OUTPUT_DIR / "paraphrase_query_evaluation.json")
errors = load_json(OUTPUT_DIR / "semantic_error_analysis.json")
comparison = load_json(OUTPUT_DIR / "keyword_vs_semantic_evaluation.json")
build = load_json(OUTPUT_DIR / "03_build_meta.json")

print("=" * 72)
print("实验3：最终汇总")
print("=" * 72)
print("Original Semantic：", original["overall_metrics"])
print("Hard Negative：", original["hard_negative_analysis"])
print("Paraphrase：", paraphrase["variant_metrics"])
print("Error Summary：", errors["summary"])
print("Lexical：", comparison["lexical_variant_metrics"])
print("Semantic：", comparison["semantic_variant_metrics"])
print("Comparison：", comparison["comparison"])

summary = {
    "experiment": "SeekDB Experiment 3 - Chinese Semantic Query",
    "implementation": "BGE-small-zh-v1.5 ONNX + pyseekdb HNSW Collection",
    "dataset": {
        "query_count": 20,
        "passage_count": 100,
        "gold_passages_per_query": 2,
        "query_variants": 3,
        "total_variant_queries": 60,
        "roles": ["gold_primary", "gold_paraphrase", "hard_negative", "topic_negative", "easy_negative"],
    },
    "build": build,
    "original_semantic_metrics": original["overall_metrics"],
    "hard_negative_analysis": original["hard_negative_analysis"],
    "paraphrase_metrics": paraphrase["variant_metrics"],
    "error_summary": errors["summary"],
    "error_examples": errors["semantic_top1_misses"],
    "lexical_metrics": comparison["lexical_variant_metrics"],
    "semantic_metrics_for_comparison": comparison["semantic_variant_metrics"],
    "comparison_summary": comparison["comparison"],
}
save_json(OUTPUT_DIR / "experiment3_final_summary.json", summary)

lines = [
    "# SeekDB 实验3：中文语义查询最终结果",
    "",
    "## 数据与实现",
    "- Query：20；Passage：100；每个 Query 2 个 Gold，共 40 个相关关系",
    "- 模型：BAAI/bge-small-zh-v1.5（ONNX，512 维，L2 归一化）",
    "- 数据库：pyseekdb Collection + HNSW（L2）",
    "",
    "## Original Query 的整体指标",
    "| 指标 | 数值 | 说明 |",
    "|---|---:|---|",
    f"| Recall@1 | {original['overall_metrics']['recall_at_1']:.4f} | 每个 Query 有 2 个 Gold，Top-1 最多命中 1 个，0.5 是理论上限 |",
    f"| Recall@3 | {original['overall_metrics']['recall_at_3']:.4f} | 40 个 Gold 中仅 1 个未进入 Top-3 |",
    f"| Recall@5 | {original['overall_metrics']['recall_at_5']:.4f} | 40 个 Gold 全部进入 Top-5 |",
    f"| Hit@1 | {original['overall_metrics']['hit_at_1']:.4f} | 20/20 个 Query 的 Top-1 至少有一个 Gold |",
    f"| MRR@10 | {original['overall_metrics']['mrr_at_10']:.4f} | 20/20 个 Query 的第一个 Gold 都是 Rank 1 |",
    f"| Hard Negative 进入 Top-10 | {original['hard_negative_analysis']['top10_count']}/20 | 平均排名 {original['hard_negative_analysis']['average_rank_when_retrieved']:.2f} |",
    "",
    "## Query 改写鲁棒性",
    "| 指标 | Original | Colloquial | Semantic Rewrite |",
    "|---|---:|---:|---:|",
]
for metric in ("recall_at_1", "recall_at_3", "recall_at_5", "hit_at_1", "hit_at_3", "mrr_at_10"):
    lines.append(
        f"| {metric} | {paraphrase['variant_metrics']['original'][metric]:.4f} "
        f"| {paraphrase['variant_metrics']['colloquial'][metric]:.4f} "
        f"| {paraphrase['variant_metrics']['semantic_rewrite'][metric]:.4f} |"
    )
lines += [
    "",
    f"- Semantic Rewrite Top-1 错误：{errors['summary']['semantic_top1_miss_count']} 个（q001、q004、q005、q016）",
    f"- Semantic Rewrite Top-3 未找全 Gold：{errors['summary']['semantic_recall3_incomplete_count']} 个（q003、q004）",
    f"- Colloquial Top-5 未找全 Gold：{errors['summary']['colloquial_recall5_incomplete_count']} 个（q003）",
    "",
    "## 词面基线 vs 语义检索",
    "| Variant | 指标 | Lexical | Semantic | Semantic - Lexical |",
    "|---|---|---:|---:|---:|",
]
for variant in ("original", "colloquial", "semantic_rewrite"):
    for metric in ("recall_at_3", "hit_at_1", "mrr_at_10"):
        lexical = comparison["lexical_variant_metrics"][variant][metric]
        semantic = comparison["semantic_variant_metrics"][variant][metric]
        lines.append(f"| {variant} | {metric} | {lexical:.4f} | {semantic:.4f} | {semantic - lexical:+.4f} |")
lines += [
    "",
    f"- Semantic 第一个 Gold 排名更好：{comparison['comparison']['semantic_better_first_gold_rank_count']} 次",
    f"- Lexical 更好：{comparison['comparison']['lexical_better_first_gold_rank_count']} 次",
    f"- 相同：{comparison['comparison']['same_first_gold_rank_count']} 次",
    f"- Semantic 独有 Top-1 成功：{comparison['comparison']['semantic_top1_only_success_count']} 次",
    f"- Lexical 独有 Top-1 成功：{comparison['comparison']['lexical_top1_only_success_count']} 次",
    "",
    "## 结论与限制",
    "- 语义检索能处理大量同义/口语改写，但并非永远优于词面检索；q016 的 Semantic Rewrite 就是反例。",
    "- 40 个 Gold 的人工 Qrels 不完备，且数据规模只有 100 条 Passage，不能据此得出工业级召回率结论。",
    "- Hard Negative 会进入 Top-10，说明 Embedding Retriever 的目标是召回候选，而不是阅读理解后给出唯一答案。",
]
(OUTPUT_DIR / "experiment3_final_summary.md").write_text("\n".join(lines), encoding="utf-8")
print("\nJSON/Markdown 汇总文件已保存到", OUTPUT_DIR)
