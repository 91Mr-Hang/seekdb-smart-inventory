# 智汇仓 · 基于 SeekDB 的智能商品与库存管理系统

> 数据库应用系统设计 · 数智系统综合应用实验  
> 选题：题目四（方向 B：商品语义搜索）  
> 核心原则：**数据库应用是主体，SeekDB 向量检索是增强。**  
> 代码仓库：<https://github.com/91Mr-Hang/seekdb-smart-inventory>  
> 验收速查：[docs/验收速查表.md](docs/验收速查表.md)

智汇仓是一个可直接运行的 B/S 商品与库存管理系统。它把商品、分类、供应商、采购入库、销售出库、库存流水、审计日志放在同一套关系模型中，并使用 **SeekDB 嵌入式数据库 + BGE 中文向量 + HNSW** 实现“用一句话找商品”。

![登录页](docs/screenshots/login.png)

---

## 1. 功能一览

| 模块 | 能力 |
|---|---|
| 身份与权限 | 管理员 / 仓库操作员 / 查询用户三类角色；服务端装饰器 + 业务层双重校验 |
| 商品管理 | 商品 CRUD、SKU 唯一约束、上下架、分类/供应商关联、低库存预警 |
| 供应商 | 供应商档案、合作状态、采购金额汇总、停用前草稿单校验 |
| 采购入库 | 创建采购单（多行明细）→ 确认入库；同一事务写库存 + 流水 + 审计 |
| 销售出库 | 行锁校验库存 → 扣减 → 写流水；并发下不允许超卖 |
| 库存流水 | before/after 快照、业务单号、操作人、时间，可追溯 |
| 统计报表 | 分类库存、库存货值、月度出入库、供应商汇总、出库 Top 8、检索质量 |
| 智能找货 | 自然语言 → BGE 512 维向量 → SeekDB L2 / HNSW 召回 → 关联实时库存 |
| 异常处理 | 库存不足、重复入库、重复 SKU、无权限、CSRF、非法数量、已下架、事务回滚 |
| 审计 | 登录、商品变更、采购入库、出库等关键动作留痕 |

### 角色权限矩阵

| 操作 | 管理员 admin | 仓库操作员 operator | 查询用户 viewer |
|---|:---:|:---:|:---:|
| 查看在售商品 / 语义检索 | ✓ | ✓ | ✓ |
| 查看成本价、供应商、库存流水 | ✓ | ✓ | — |
| 新建 / 编辑 / 下架商品 | ✓ | — | — |
| 供应商档案维护 | ✓ | 只读 | — |
| 创建采购单、确认入库 | ✓ | ✓ | — |
| 销售出库 | ✓ | ✓ | — |
| 统计报表 | ✓ | ✓ | — |
| 审计日志 | ✓ | — | — |

> 前端隐藏按钮只是体验优化；所有权限都在 Flask 路由和 service 层再次检查，数据库还有外键、CHECK、唯一约束兜底。

---

## 2. 技术栈

- **数据库**：SeekDB 嵌入式（MySQL 兼容协议），业务表使用 InnoDB，商品表使用 `ORGANIZATION = HEAP` + `VECTOR(512)` + HNSW 向量索引
- **访问方式**：`pylibseekdb` 启动本地 SeekDB → PyMySQL 连接本地 MySQL 端点 → 参数化 SQL + `DictCursor` + 真正的事务
- **Web**：Python 3.12 + Flask 3.1 + Jinja2，纯 CSS / 原生 JS，无 CDN、无前端构建
- **Embedding**：`BAAI/bge-small-zh-v1.5` ONNX（512 维，CLS pooling + L2 normalize），查询加 BGE 中文检索指令
- **实验 0/3**：`labs/lab0_basics.py` 使用 pyseekdb Collection API；`labs/experiment3/` 按指导书 00 → 09 完整复现 20 Query / 100 Passage 的语义检索教程；`labs/lab3_semantic_demo.py` 在综合系统中复用同一套 BGE + SeekDB

### 数据流

```text
浏览器
  │  HTTP + Session + CSRF
  ▼
Flask 路由 / 权限装饰器
  │
  ├── 业务 service ── PyMySQL ── SeekDB（关系表 / JOIN / 事务 / 行锁）
  │                                  │
  │                                  └── products.embedding VECTOR(512) + HNSW
  │
  └── 语义检索 service ── BGE ONNX 编码 ── l2_distance(...) + SQL 过滤
```

业务数据和向量数据在**同一个 SeekDB 数据库**里；检索结果通过 `JOIN products/categories/suppliers` 回到实时价格、库存、状态，不存在“向量库与业务库两份数据不同步”的问题。

---

## 3. 快速开始

### 3.1 环境要求

- Python **3.12**（`pylibseekdb` 的原生轮子按 3.12 构建；不要用 3.13/3.14）
- Windows 10/11 或 Ubuntu 24.04（WSL2 也可以）
- 约 300 MB 磁盘（含 95 MB BGE ONNX 模型）
- 不需要 Docker、MySQL 服务或外部 Embedding API

### 3.2 Windows PowerShell

```powershell
cd smart_inventory
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 首次运行：建库、建表、写入 40 款商品与 115 条流水、生成 40 条 BGE 向量
python init_db.py

# 启动
python run.py
```

打开 <http://127.0.0.1:5000>。

> **本机提示**：如果 PATH 里的 `python` 是 3.13，上面的 `python -m venv` 会得到 3.12 之外的虚拟环境，`pylibseekdb` 无法安装。本项目已用 Python 3.12 建好 `.venv`，可直接运行
> `.\.venv\Scripts\python.exe run.py`；重新创建虚拟环境时请把 `python` 换成 Python 3.12 的绝对路径。

也可以直接执行：

```powershell
.\run.ps1
```

### 3.3 Ubuntu / WSL2

```bash
cd smart_inventory
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python init_db.py
python run.py
```

### 3.4 演示账号

| 用户名 | 密码 | 角色 | 说明 |
|---|---|---|---|
| `admin` | `Admin@123` | 管理员 | 全部功能 |
| `operator` | `Oper@123` | 仓库操作员 | 入库、出库、报表、供应商只读 |
| `viewer` | `View@123` | 查询用户 | 公开商品目录 + 智能找货 |

> 账号密码仅用于课程演示，生产环境请立即修改，并设置 `SMART_INV_SECRET_KEY`。

### 3.5 BGE 模型

仓库默认包含：

```text
models/bge-small-zh-v1.5/
  model.onnx
  tokenizer.json
  config.json
  ...
```

如果模型缺失：

```bash
python tools/download_model.py
```

或手动把 `BAAI/bge-small-zh-v1.5` 的 ONNX 文件放到该目录。也可以通过环境变量指定：

```bash
set SMART_INV_MODEL_DIR=D:\models\bge-small-zh-v1.5
```

---

## 4. 目录结构

```text
smart_inventory/
├─ app/
│  ├─ __init__.py            # Flask 工厂、CSRF、错误处理、模板过滤器
│  ├─ routes.py              # 页面路由 + JSON 检索 API
│  ├─ templates/             # Jinja2 页面
│  └─ static/                # CSS / JS / 自动生成的商品 SVG
├─ services/
│  ├─ products.py            # 商品 CRUD、校验、向量重建、相似商品
│  ├─ suppliers.py           # 供应商
│  ├─ inventory.py           # 采购单、入库事务、出库事务、流水
│  ├─ search.py              # BGE 查询、SeekDB 向量 SQL、检索日志
│  ├─ reports.py             # JOIN / 聚合 / 仪表盘
│  └─ audit.py               # 审计日志
├─ sql/
│  ├─ schema.sql             # 建库、9 张表、5 个视图、约束、索引
│  ├─ seed.sql               # 初始化测试数据（可重复执行）
│  └─ queries.sql            # 答辩用关键 SQL
├─ labs/
│  ├─ lab0_basics.py         # 实验0：pyseekdb Collection 基础操作
│  ├─ lab3_semantic_demo.py  # 实验3方法在综合系统中的 5 组应用查询
│  └─ experiment3/           # 实验3完整复现：00–09、20 Query/100 Passage、Recall/Hit/MRR
│     ├─ 00_check_env.py … 09_final_summary.py
│     ├─ data/               # 生成的 corpus / queries / qrels
│     ├─ output/             # 指标 JSON 与 Markdown
│     └─ run_all.py          # 一键运行 00 → 09
├─ tests/test_system.py      # 14 个真实 SeekDB 集成测试
├─ tools/
│  ├─ generate_seed.py       # 生成 seed.sql 与商品 SVG
│  └─ download_model.py      # 下载 BGE ONNX
├─ docs/screenshots/         # 系统截图
├─ report/                   # 实验报告 DOCX / PDF
├─ init_db.py                # 初始化数据库 + 向量
├─ run.py                    # 启动入口
├─ config.py / db.py / embeddings.py / security.py / errors.py
└─ requirements.txt
```

---

## 5. 数据库设计

### 5.1 表与关系

| 表 | 作用 | 关键约束 |
|---|---|---|
| `users` | 用户与角色 | `username` 唯一；角色 CHECK |
| `categories` | 商品分类 | 分类名唯一 |
| `suppliers` | 供应商 | 编码唯一；状态 CHECK |
| `products` | 商品主数据 | SKU 唯一；分类/供应商外键；价格、库存 CHECK；`embedding VECTOR(512)` |
| `purchase_orders` | 采购单头 | 单号唯一；状态 CHECK；供应商外键 |
| `purchase_order_items` | 采购明细 | `(order_id, product_id)` 唯一；数量 > 0；已入库 ≤ 采购量 |
| `stock_movements` | 库存流水 | 入库/出库与 before/after 必须平衡的 CHECK；外键 |
| `search_logs` | 语义检索日志 | 记录查询、结果数、耗时、Top1 |
| `audit_logs` | 审计日志 | 与业务事务一起提交/回滚 |

```text
categories 1 ─── N products N ─── 1 suppliers
                     │
                     ├── N purchase_order_items N ─── 1 purchase_orders
                     └── N stock_movements
users 1 ─── N purchase_orders（created_by）
users 1 ─── N stock_movements（operator_id）
users 1 ─── N search_logs / audit_logs
```

### 5.2 索引

- `products`：`uk_products_sku`、`idx_products_category`、`idx_products_supplier`、`idx_products_status_stock`、`idx_products_name`、**`idx_products_vec`（HNSW，L2）**
- `stock_movements`：`(product_id, created_at)`、`(movement_type, created_at)`、`order_no`
- `purchase_orders`：`(status, created_at)`、`supplier_id`
- `purchase_order_items`：`(order_id, product_id)` 唯一、`product_id`
- `search_logs` / `audit_logs`：时间、用户

> SeekDB 某些版本的 ENUM 索引扫描存在兼容性问题，因此状态列统一使用 `VARCHAR + CHECK`，既保持可读性，也避免索引扫描异常。

### 5.3 视图与统计

`v_product_stock`、`v_low_stock`、`v_monthly_flow`、`v_category_stats`、`v_supplier_stats` 用于报表与页面查询；应用中的多表 JOIN、聚合统计、低库存预警均可直接在 `sql/queries.sql` 中找到。

---

## 6. 核心业务与事务

### 6.1 确认入库（`services/inventory.py`）

```text
BEGIN
  SELECT ... FROM purchase_orders WHERE id=? FOR UPDATE      -- 锁采购单，防重复入库
  校验状态必须是 draft
  按 product_id 排序，SELECT ... FROM products ... FOR UPDATE -- 固定锁顺序，防死锁
  校验商品存在、在售、未重复入库
  for each item:
      UPDATE products SET stock = stock + qty
      INSERT stock_movements (before, after, ref_id=采购单)
      UPDATE purchase_order_items SET received_qty = quantity
  UPDATE purchase_orders SET status='received', received_at=NOW()
  INSERT audit_logs
COMMIT
```

任意一行失败 → 整个事务回滚，不会出现“部分商品加了库存、采购单还是草稿”。

### 6.2 销售出库

```text
BEGIN
  SELECT ... FROM products WHERE id=? FOR UPDATE
  校验 status='on_sale' 且 quantity <= stock
  UPDATE products SET stock = stock - quantity
  INSERT stock_movements（ref_type='sale'）
  INSERT audit_logs
COMMIT
```

测试 `test_13_concurrent_outbound_does_not_oversell` 用两个线程同时出库 4 件（库存 5 件），结果严格为一个成功、一个库存不足，最终库存 1。

### 6.3 异常与回滚

- 库存不足：409 + 明确提示，库存与流水都不变
- 重复入库：409，采购单状态已 `received` 时拒绝
- 重复 SKU / 供应商编码：唯一索引 1062 → 友好提示
- 商品仍有库存：拒绝下架
- 无权限：403；CSRF 缺失：400；数据不存在：404
- 所有数据库异常统一回滚并记录日志

---

## 7. SeekDB 智能检索

### 7.1 写入

商品新增/修改时，在同一事务中：

1. 取 `name + description`；
2. BGE ONNX 编码为 512 维归一化向量；
3. `UPDATE products SET embedding = %s`；
4. 审计日志记录“重建语义向量”。

下架/删除：`status='off_sale'`，检索 SQL 始终带 `p.status='on_sale'`，因此立即从结果中消失；历史流水保留。

### 7.2 查询

```sql
SELECT p.id, p.sku, p.name, p.price, p.stock, p.unit,
       c.name AS category_name,
       l2_distance(p.embedding, %s) AS distance
FROM products p
JOIN categories c ON c.id = p.category_id
JOIN suppliers s ON s.id = p.supplier_id
WHERE p.status = 'on_sale' AND p.embedding IS NOT NULL
  AND p.category_id = %s          -- 可选结构化过滤
  AND p.price <= %s               -- 可选价格过滤
  AND p.stock > 0                 -- 可选只看有货
ORDER BY distance APPROXIMATE
LIMIT %s;
```

- 无结构化过滤时使用 `APPROXIMATE` 走 HNSW；有过滤时改用精确距离，避免近似候选集丢过滤条件。
- 索引刚建好时可能短暂返回空，服务自动回退到精确检索，并在页面显示“HNSW 预热中”。
- 结果同时显示价格、库存、分类、供应商、相似度、L2 距离，不是独立的图片/文本列表。

### 7.3 相似度解释

所有商品向量与查询向量都做了 L2 归一化，因此：

```text
cos(q, p) = 1 - d² / 2
```

页面展示的“语义相似度”是余弦换算值，**只用于排序参考，不是概率**；因此不设固定阈值判断“相关/不相关”，而是按排名给“最相关 / 高度相关 / 相关 / 探索”标签。

### 7.4 权限

当前题目面向公开商品目录，检索只返回 `on_sale` 商品；成本价、供应商联系方式、库存流水仅管理员/操作员可见。未来若扩展“私有商品/客户数据”，应在 SQL 的 `WHERE` 中加入数据权限条件，而不是只靠提示词隐藏。

---

## 8. 运行测试

```bash
# 全部集成测试（使用临时 SeekDB 目录，不会破坏演示库）
python -m unittest discover -s tests -v
```

覆盖：

1. 商品创建 → 向量写入 → 语义检索 → 修改后重建向量 → 下架后不可检索
2. 重复 SKU
3. 供应商编码唯一
4. 采购入库 → 重复入库拒绝 → 出库 → 库存不足回滚
5. 非法出库数量
6. 采购单重复行
7. 两线程并发出库不超卖
8. 三种角色的页面权限、viewer 成本价不泄露
9. CSRF 校验
10. 登录失败 401
11. 下架商品不进入 viewer 检索结果
12. 5 组语义检索 Top-5 命中
13. 检索日志写入
14. 视图与聚合

实际测试结果：

```text
Ran 14 tests in 6.715s
OK
```

测试输出保存在 `docs/test_output.txt`。

### 实验 0 / 3

```bash
# 实验0：3 维人工向量
python labs/lab0_basics.py

# 实验3完整教程：00 → 09，20 Query / 100 Passage，60 次改写检索
python labs/experiment3/run_all.py

# 实验3方法在综合系统商品库上的 5 组应用查询
python labs/lab3_semantic_demo.py
```

输出：

- `docs/lab0_output.txt`
- `docs/experiment3_output.txt`（00–09 完整运行日志）
- `docs/experiment3_summary.md`（指标汇总）
- `docs/lab3_output.txt`（综合系统 5 组查询）

实验3核心结果：

| 指标 | 结果 |
|---|---:|
| Original Recall@1 / Recall@3 / Recall@5 | 0.5000 / 0.9750 / 1.0000 |
| Original Hit@1 / MRR@10 | 1.0000 / 1.0000 |
| Hard Negative 进入 Top-10 | 19/20，平均排名 4.63，均在首个 Gold 之后 |
| Semantic Rewrite Hit@1 / MRR | 0.8000 / 0.9000 |
| Character TF-IDF vs Semantic（Original R@3） | 0.6750 vs 0.9750 |

> 指导书用 sentence-transformers + PyTorch；本实现用 ONNX Runtime 加载同一个 BGE 模型，
> 512 维、Query Instruction 和 L2 归一化完全一致，步骤 01 的余弦值与指导书实机结果相同。

---

## 9. 截图

| 页面 | 截图 |
|---|---|
| 登录 | ![登录](docs/screenshots/login.png) |
| 管理员运营概览 | ![概览](docs/screenshots/dashboard_admin.png) |
| 商品目录 | ![商品](docs/screenshots/products.png) |
| 商品详情 + 语义相似商品 | ![详情](docs/screenshots/product_detail.png) |
| 智能找货结果 | ![检索](docs/screenshots/search.png) |
| 新建采购单 | ![采购](docs/screenshots/inbound_new.png) |
| 统计报表 | ![报表](docs/screenshots/reports.png) |

> 截图中的商品图片是自动生成的 SVG 示意图；商品名称、简介、价格、库存均为课程虚构数据。

---

## 10. 常见问题

**Q1：`pip install pylibseekdb` 失败 / 找不到 wheel**  
使用 Python 3.12。`pylibseekdb==1.4.1.post3` 提供 Windows x86_64 和 Linux x86_64/aarch64 的 cp312 轮子；3.13/3.14 可能没有对应轮子。

**Q2：`database is locked` 或 “initialized twice”**  
嵌入式 SeekDB 同一数据目录同时只允许一个进程打开。不要同时运行两个 `python run.py`，也不要在应用运行时执行 `init_db.py`。先停止服务，再初始化。

**Q3：语义检索返回 0 条**  
先确认 `models/bge-small-zh-v1.5/model.onnx` 存在；再确认 `products.embedding` 非空。首次初始化后 HNSW 索引需要几秒预热，系统会自动回退精确检索。

**Q4：想重置演示数据**  
停止服务后执行：

```bash
python init_db.py
```

会删除并重建 `smart_inventory` 数据库，重新生成 40 款商品、115 条流水和全部向量。

**Q5：端口被占用**  
```bash
set SMART_INV_PORT=5001
python run.py
```

**Q6：如何修改密码/密钥**  
演示账号在 `sql/seed.sql` 中；生产环境请用 `security.hash_password` 生成新哈希，并设置环境变量 `SMART_INV_SECRET_KEY`。

---

## 11. 实验报告与提交材料

- 报告：`report/数据库应用系统设计实验报告_智汇仓.docx`（按课程模板排版）
- PDF：`report/数据库应用系统设计实验报告_智汇仓.pdf`
- SQL：`sql/schema.sql`、`sql/seed.sql`、`sql/queries.sql`
- 代码：本目录
- 测试：`tests/test_system.py`、`docs/test_output.txt`
- 演示截图：`docs/screenshots/`
- 实验 0/3 输出：`docs/lab0_output.txt`、`docs/experiment3_output.txt`、`docs/experiment3_summary.md`、`docs/lab3_output.txt`
- 实验3完整脚本：`labs/experiment3/`（00–09）
- 实验0→3实现详解：`docs/实验0到实验3实现详解.md`

提交前请把报告封面中的学院、专业、班级、姓名、学号、组号替换为真实信息。
