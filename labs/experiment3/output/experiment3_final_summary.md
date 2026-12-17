# SeekDB 实验3：中文语义查询最终结果

## 数据与实现
- Query：20；Passage：100；每个 Query 2 个 Gold，共 40 个相关关系
- 模型：BAAI/bge-small-zh-v1.5（ONNX，512 维，L2 归一化）
- 数据库：pyseekdb Collection + HNSW（L2）

## Original Query 的整体指标
| 指标 | 数值 | 说明 |
|---|---:|---|
| Recall@1 | 0.5000 | 每个 Query 有 2 个 Gold，Top-1 最多命中 1 个，0.5 是理论上限 |
| Recall@3 | 0.9750 | 40 个 Gold 中仅 1 个未进入 Top-3 |
| Recall@5 | 1.0000 | 40 个 Gold 全部进入 Top-5 |
| Hit@1 | 1.0000 | 20/20 个 Query 的 Top-1 至少有一个 Gold |
| MRR@10 | 1.0000 | 20/20 个 Query 的第一个 Gold 都是 Rank 1 |
| Hard Negative 进入 Top-10 | 19/20 | 平均排名 4.63 |

## Query 改写鲁棒性
| 指标 | Original | Colloquial | Semantic Rewrite |
|---|---:|---:|---:|
| recall_at_1 | 0.5000 | 0.5000 | 0.4000 |
| recall_at_3 | 0.9750 | 0.9500 | 0.9500 |
| recall_at_5 | 1.0000 | 0.9750 | 1.0000 |
| hit_at_1 | 1.0000 | 1.0000 | 0.8000 |
| hit_at_3 | 1.0000 | 1.0000 | 1.0000 |
| mrr_at_10 | 1.0000 | 1.0000 | 0.9000 |

- Semantic Rewrite Top-1 错误：4 个（q001、q004、q005、q016）
- Semantic Rewrite Top-3 未找全 Gold：2 个（q003、q004）
- Colloquial Top-5 未找全 Gold：1 个（q003）

## 词面基线 vs 语义检索
| Variant | 指标 | Lexical | Semantic | Semantic - Lexical |
|---|---|---:|---:|---:|
| original | recall_at_3 | 0.6750 | 0.9750 | +0.3000 |
| original | hit_at_1 | 0.6000 | 1.0000 | +0.4000 |
| original | mrr_at_10 | 0.7458 | 1.0000 | +0.2542 |
| colloquial | recall_at_3 | 0.4500 | 0.9500 | +0.5000 |
| colloquial | hit_at_1 | 0.6000 | 1.0000 | +0.4000 |
| colloquial | mrr_at_10 | 0.6493 | 1.0000 | +0.3507 |
| semantic_rewrite | recall_at_3 | 0.6250 | 0.9500 | +0.3250 |
| semantic_rewrite | hit_at_1 | 0.7500 | 0.8000 | +0.0500 |
| semantic_rewrite | mrr_at_10 | 0.8583 | 0.9000 | +0.0417 |

- Semantic 第一个 Gold 排名更好：19 次
- Lexical 更好：1 次
- 相同：40 次
- Semantic 独有 Top-1 成功：18 次
- Lexical 独有 Top-1 成功：1 次

## 结论与限制
- 语义检索能处理大量同义/口语改写，但并非永远优于词面检索；q016 的 Semantic Rewrite 就是反例。
- 40 个 Gold 的人工 Qrels 不完备，且数据规模只有 100 条 Passage，不能据此得出工业级召回率结论。
- Hard Negative 会进入 Top-10，说明 Embedding Retriever 的目标是召回候选，而不是阅读理解后给出唯一答案。