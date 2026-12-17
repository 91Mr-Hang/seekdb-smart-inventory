# 实验3：中文语义查询（完整复现）

本目录按课程指导书的 **00 → 09** 顺序完整复现实验3，并在综合系统中复用同一套 BGE + SeekDB 技术。

## 与指导书的差异

指导书使用 `sentence-transformers` + PyTorch 加载 BGE；本项目使用 **ONNX Runtime** 加载同一个
`BAAI/bge-small-zh-v1.5` 模型：

- 同一个模型、同样 512 维、同样 Query Instruction、同样 L2 归一化；
- 不需要下载约 2 GB 的 PyTorch，适合课程离线环境；
- 步骤 01 的余弦/距离与指导书实机结果一致（A=0.560069，B=0.621312，C=0.586808，D=0.388206）。

## 运行

在项目根目录：

```bash
python labs/experiment3/run_all.py
```

或者逐个执行：

```bash
cd labs/experiment3
python 00_check_env.py
python 01_semantic_similarity_demo.py
python 02_prepare_semantic_dataset.py
python 03_build_semantic_seekdb.py
python 04_single_semantic_query.py
python 05_evaluate_semantic_retrieval.py
python 06_paraphrase_query_test.py
python 07_error_analysis.py
python 08_keyword_vs_semantic.py
python 09_final_summary.py
```

## 数据与结果

- 20 Query / 100 Passage（每个 Query 2 个 Gold，共 40 个相关关系）
- 5 种角色各 20 条：gold_primary / gold_paraphrase / hard_negative / topic_negative / easy_negative
- 3 种 Query 表达：Original / Colloquial / Semantic Rewrite，共 60 次检索
- 完整输出：`docs/experiment3_output.txt`
- 指标汇总：`docs/experiment3_summary.md`
- 中间结果：`labs/experiment3/output/*.json`

核心结果：

| 指标 | 结果 |
|---|---:|
| Original Recall@1 | 0.5000（每个 Query 2 个 Gold，这是理论上限） |
| Original Recall@3 | 0.9750 |
| Original Recall@5 | 1.0000 |
| Original Hit@1 | 1.0000 |
| Original MRR@10 | 1.0000 |
| Hard Negative 进入 Top-10 | 19/20，平均排名 4.63，没有一个排在首个 Gold 前 |
| Semantic Rewrite Hit@1 / MRR | 0.8000 / 0.9000 |
| 词面 TF-IDF vs Semantic（Original R@3） | 0.6750 vs 0.9750 |

## 数据许可

数据集来自课程实验指导书，仅用于本课程实验；商品/业务数据为课程虚构数据，不涉及真实用户。
