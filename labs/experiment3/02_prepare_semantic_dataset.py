"""02_prepare_semantic_dataset.py — 生成 20 Query / 100 Passage 教学数据。"""
from __future__ import annotations

from collections import Counter

from common import DATA_DIR, ensure_dirs, save_json
from dataset_cases import CASES

ROLES = [
    ("gold_primary", True),
    ("gold_paraphrase", True),
    ("hard_negative", False),
    ("topic_negative", False),
    ("easy_negative", False),
]

ensure_dirs()
queries = []
corpus = []
qrels = {}
for index, case in enumerate(CASES, start=1):
    qid = case["query_id"]
    queries.append({
        "id": qid,
        "text": case["query"],
        "domain": case["domain"],
        "topic": case["topic"],
    })
    relevant = []
    for role_index, (role, is_relevant) in enumerate(ROLES, start=1):
        pid = f"p{index:03d}_{role_index}"
        corpus.append({
            "id": pid,
            "text": case[role],
            "domain": case["domain"],
            "topic": case["topic"],
            "role": role,
            "source_query_id": qid,
        })
        if is_relevant:
            relevant.append(pid)
    qrels[qid] = {"relevant_ids": relevant}

assert len(queries) == 20 and len(corpus) == 100
assert sum(len(v["relevant_ids"]) for v in qrels.values()) == 40
assert len({x["id"] for x in queries}) == 20
assert len({x["id"] for x in corpus}) == 100
assert len({x["text"] for x in corpus}) == 100

print("Query数量：", len(queries))
print("Passage数量：", len(corpus))
print("Query-Passage相关关系数量：", sum(len(v["relevant_ids"]) for v in qrels.values()))
print("Passage角色统计：", dict(Counter(x["role"] for x in corpus)))
print("Query Domain统计：", dict(Counter(x["domain"] for x in queries)))
print("每个 Query 的 Gold 数：", sorted({len(v["relevant_ids"]) for v in qrels.values()}))

save_json(DATA_DIR / "semantic_corpus.json", corpus)
save_json(DATA_DIR / "semantic_queries.json", queries)
save_json(DATA_DIR / "semantic_qrels.json", qrels)
save_json(DATA_DIR / "semantic_dataset_summary.json", {
    "dataset_name": "seekdb_semantic_small",
    "query_count": 20,
    "passage_count": 100,
    "relevant_passages_per_query": 2,
    "total_relevant_pairs": 40,
    "roles": [role for role, _ in ROLES],
})
print("实验3小型语义检索数据集准备完成")
