# 提交说明（请提交前替换个人信息）

- 课程：数据库应用系统设计
- 实验：数智系统综合应用实验
- 选题：题目四 · 方向 B：商品语义搜索
- 题目：**智汇仓 · 基于 SeekDB 的智能商品与库存管理系统**
- 组号：________
- 成员：成员A（姓名/学号）、成员B（姓名/学号）、成员C（姓名/学号）
- 任课教师：赵鸿尧
- 代码仓库：<https://github.com/91Mr-Hang/seekdb-smart-inventory>

## 交付文件

| 文件/目录 | 说明 |
|---|---|
| `report/数据库应用系统设计实验报告_智汇仓.docx` | 按课程模板排版的实验报告（49 页） |
| `report/数据库应用系统设计实验报告_智汇仓.pdf` | 报告 PDF，目录已更新 |
| `README.md` | 依赖、配置、启动、账号、测试、FAQ |
| `docs/验收速查表.md` | 第一次验收：完成度核对、8 分钟演示顺序、代码文件:行号速查 |
| `sql/schema.sql` | 建库、9 张表、5 个视图、约束、索引 |
| `sql/seed.sql` | 40 款商品、7 家供应商、3 张采购单、115 条流水 |
| `sql/queries.sql` | 答辩用 JOIN、聚合、事务、向量检索 SQL |
| `app/`、`services/` | Flask 页面、权限、业务、事务、语义检索代码 |
| `tests/test_system.py` | 14 个真实 SeekDB 集成测试 |
| `docs/test_output.txt` | 测试输出（14 tests，OK） |
| `docs/lab0_output.txt` | 实验0 pyseekdb 输出 |
| `docs/experiment3_output.txt` | 实验3 完整教程 00–09 运行日志 |
| `docs/experiment3_summary.md` | 实验3 指标汇总（20 Query/100 Passage） |
| `docs/lab3_output.txt` | 实验3 方法在综合系统中的 5 组应用查询 |
| `docs/screenshots/` | 实际运行截图 |
| `labs/` | 实验0、实验3完整复现（00–09，20 Query/100 Passage）和综合系统语义应用脚本 |

## 快速运行

```bash
# Python 3.12
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/WSL: source .venv/bin/activate
pip install -r requirements.txt
python init_db.py
python run.py
```

访问 <http://127.0.0.1:5000>，演示账号：

- `admin / Admin@123`（管理员）
- `operator / Oper@123`（仓库操作员）
- `viewer / View@123`（查询用户）

## 提交前检查

- [ ] 报告封面、附录 B 分工表的姓名/学号/组号已替换
- [ ] 演示视频（评优必备）已录制，建议按 `README.md` 第 8 节流程讲解
- [ ] 确认提交包中不包含 `instance/`（本地数据库目录）
- [ ] 若平台限制附件大小，可不打包 `models/bge-small-zh-v1.5/model.onnx`，让学生按 README 运行 `python tools/download_model.py`

- `docs/实验0到实验3实现详解.md`：从实验0到实验3的逐步实现说明（含代码、指标与常见误解）
