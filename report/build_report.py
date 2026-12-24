"""Build the course experiment report (DOCX) from the actual project outputs.

Run from the project root:
    python report/build_report.py
Then use Word COM (see README or the command below) to update the TOC and export PDF.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BASE = Path(__file__).resolve().parents[1]
FIG = BASE / "report" / "figures"
SHOT = BASE / "docs" / "screenshots"
OUT_DOCX = BASE / "report" / "数据库应用系统设计实验报告_智汇仓.docx"

BODY_FONT = "宋体"
HEAD_FONT = "黑体"
CODE_FONT = "Consolas"
INK = RGBColor(0x1F, 0x29, 0x37)
MUTED = RGBColor(0x66, 0x70, 0x85)
BRAND = RGBColor(0x1D, 0x4E, 0xD8)

figure_no = 0
table_no = 0


# ---------------------------------------------------------------------------
# Low-level formatting helpers
# ---------------------------------------------------------------------------
def set_run_font(run, name=BODY_FONT, size=12, bold=None, color=None, italic=None):
    run.font.name = name
    run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color is not None:
        run.font.color.rgb = color
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), name)
    rfonts.set(qn("w:ascii"), name)
    rfonts.set(qn("w:hAnsi"), name)


def set_cell_shading(cell, fill: str):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def set_cell_margins(table, top=60, start=70, bottom=60, end=70):
    tbl_pr = table._tbl.tblPr
    mar = OxmlElement("w:tblCellMar")
    for tag, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = OxmlElement(f"w:{tag}")
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")
        mar.append(node)
    tbl_pr.append(mar)


def set_repeat_table_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def set_paragraph_shading(paragraph, fill="F3F4F6"):
    p_pr = paragraph._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    p_pr.append(shd)
    borders = OxmlElement("w:pBdr")
    for edge in ("top", "left", "bottom", "right"):
        border = OxmlElement(f"w:{edge}")
        border.set(qn("w:val"), "single")
        border.set(qn("w:sz"), "4")
        border.set(qn("w:space"), "3")
        border.set(qn("w:color"), "DDE3EE")
        borders.append(border)
    p_pr.append(borders)


def _add_field(paragraph, instruction: str, placeholder: str = ""):
    """Insert a Word field using separate runs (the form Word expects)."""
    begin_run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    begin_run._r.append(begin)

    instr_run = paragraph.add_run()
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = instruction
    instr_run._r.append(instr)

    sep_run = paragraph.add_run()
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    sep_run._r.append(sep)

    result_run = paragraph.add_run(placeholder)
    set_run_font(result_run, BODY_FONT, 9, color=MUTED)

    end_run = paragraph.add_run()
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    end_run._r.append(end)


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("第 ")
    set_run_font(run, BODY_FONT, 9, color=MUTED)
    _add_field(paragraph, " PAGE ", "1")
    run3 = paragraph.add_run(" 页")
    set_run_font(run3, BODY_FONT, 9, color=MUTED)


def add_toc(doc: Document):
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
    _add_field(paragraph, ' TOC \\o "1-3" \\h \\z \\u ', "目录将在 Word 中自动更新；如未更新，请右键选择“更新域”。")


def add_update_fields(doc: Document):
    settings = doc.settings.element
    node = OxmlElement("w:updateFields")
    node.set(qn("w:val"), "true")
    settings.append(node)


# ---------------------------------------------------------------------------
# High-level content helpers
# ---------------------------------------------------------------------------
def body(text="", *, bold_lead=None, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_indent=True,
         size=12, color=INK, space_after=0, space_before=0, line=1.5):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.alignment = align
    pf.line_spacing = line
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.first_line_indent = Pt(24) if first_indent else None
    if bold_lead:
        lead = p.add_run(bold_lead)
        set_run_font(lead, BODY_FONT, size, bold=True, color=color)
    # Very small markdown-like bold segments are useful for definitions.
    parts = text.split("**")
    for index, part in enumerate(parts):
        if not part:
            continue
        run = p.add_run(part)
        set_run_font(run, BODY_FONT, size, bold=(index % 2 == 1), color=color)
    return p


def bullet(text, size=12):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf.line_spacing = 1.5
    pf.left_indent = Cm(0.74)
    pf.first_line_indent = Cm(-0.37)
    run = p.add_run("• ")
    set_run_font(run, BODY_FONT, size, bold=True, color=BRAND)
    parts = text.split("**")
    for index, part in enumerate(parts):
        if not part:
            continue
        r = p.add_run(part)
        set_run_font(r, BODY_FONT, size, bold=(index % 2 == 1), color=INK)
    return p


def h1(text, *, page_break=True):
    if page_break:
        doc.add_page_break()
    p = doc.add_heading(text, level=1)
    p.paragraph_format.page_break_before = False
    return p


def h2(text):
    return doc.add_heading(text, level=2)


def h3(text):
    return doc.add_heading(text, level=3)


def caption(text, *, figure=False):
    global figure_no, table_no
    if figure:
        figure_no += 1
        text = f"图 {figure_no}  {text}"
    else:
        table_no += 1
        text = f"表 {table_no}  {text}"
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(7)
    p.paragraph_format.first_line_indent = None
    run = p.add_run(text)
    set_run_font(run, BODY_FONT, 10.5, bold=(not figure), color=MUTED)
    return p


def figure(path: Path, text: str, width_cm=15.0):
    if not path.exists():
        raise FileNotFoundError(path)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.first_line_indent = None
    p.add_run().add_picture(str(path), width=Cm(width_cm))
    caption(text, figure=True)


def table(headers, rows, widths, text, *, font_size=8.5, header_size=8.5, align_center=None,
          keep_together=True):
    cap = caption(text)
    cap.paragraph_format.keep_with_next = True
    # Content width is 21.0 - 2.8 - 2.3 = 15.9 cm; keep a little safety margin.
    total_width = sum(widths)
    if total_width > 15.6:
        widths = [w * 15.6 / total_width for w in widths]
    table_obj = doc.add_table(rows=1, cols=len(headers))
    table_obj.style = "Table Grid"
    table_obj.alignment = WD_TABLE_ALIGNMENT.CENTER
    table_obj.autofit = False
    tbl_pr = table_obj._tbl.tblPr
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tbl_pr.append(layout)
    for index, width in enumerate(widths):
        table_obj.columns[index].width = Cm(width)
    set_cell_margins(table_obj)
    hdr = table_obj.rows[0]
    set_repeat_table_header(hdr)
    for index, head in enumerate(headers):
        cell = hdr.cells[index]
        cell.width = Cm(widths[index])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, "1E3A8A")
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = 1.0
        run = p.add_run(head)
        set_run_font(run, BODY_FONT, header_size, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))
        p.paragraph_format.keep_with_next = True
    for row_data in rows:
        row = table_obj.add_row()
        for index, value in enumerate(row_data):
            cell = row.cells[index]
            cell.width = Cm(widths[index])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.first_line_indent = None
            if align_center and index in align_center:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(str(value))
            set_run_font(run, BODY_FONT, font_size, color=INK)
    # Keep the table from being separated from its caption.  Short tables are
    # kept on one page; long data-dictionary tables may split with a repeated
    # header so the report does not get huge blank areas.
    for row_index, row in enumerate(table_obj.rows):
        tr_pr = row._tr.get_or_add_trPr()
        cant_split = OxmlElement("w:cantSplit")
        tr_pr.append(cant_split)
        if keep_together and row_index < len(table_obj.rows) - 1:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    paragraph.paragraph_format.keep_with_next = True
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def code(text: str, *, size=8.5, title=None):
    if title:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(2)
        run = p.add_run(title)
        set_run_font(run, BODY_FONT, 10, bold=True, color=INK)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.left_indent = Cm(0.3)
    p.paragraph_format.right_indent = Cm(0.1)
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(7)
    p.paragraph_format.first_line_indent = None
    set_paragraph_shading(p, "F5F7FB")
    run = p.add_run(text)
    set_run_font(run, CODE_FONT, size, color=RGBColor(0x1F, 0x29, 0x37))
    return p


def note(text):
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = None
    p.paragraph_format.space_after = Pt(7)
    p.paragraph_format.line_spacing = 1.3
    run = p.add_run(text)
    set_run_font(run, BODY_FONT, 10.5, italic=True, color=MUTED)


# ---------------------------------------------------------------------------
# Styles, cover, abstract, TOC
# ---------------------------------------------------------------------------
doc = Document()
section = doc.sections[0]
section.page_width = Cm(21.0)
section.page_height = Cm(29.7)
section.left_margin = Cm(2.8)
section.right_margin = Cm(2.3)
section.top_margin = Cm(2.4)
section.bottom_margin = Cm(2.2)

styles = doc.styles
normal = styles["Normal"]
normal.font.name = BODY_FONT
normal.font.size = Pt(12)
normal.font.color.rgb = INK
normal.paragraph_format.line_spacing = 1.5
normal.paragraph_format.space_after = Pt(0)
normal.paragraph_format.first_line_indent = Pt(24)
normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
normal._element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)

for level, size in ((1, 16), (2, 14), (3, 12)):
    style = styles[f"Heading {level}"]
    style.font.name = HEAD_FONT
    style.font.size = Pt(size)
    style.font.bold = True
    style.font.color.rgb = INK
    style._element.rPr.rFonts.set(qn("w:eastAsia"), HEAD_FONT)
    style.paragraph_format.first_line_indent = None
    style.paragraph_format.keep_with_next = True
    style.paragraph_format.space_before = Pt(12 if level == 1 else 10)
    style.paragraph_format.space_after = Pt(7)
    style.paragraph_format.line_spacing = 1.3

# Cover --------------------------------------------------------------------
for _ in range(2):
    doc.add_paragraph()
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = p.add_run("数据库应用系统设计")
set_run_font(run, HEAD_FONT, 26, bold=True, color=INK)
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = p.add_run("实 验 报 告")
set_run_font(run, HEAD_FONT, 34, bold=True, color=INK)
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(6)
run = p.add_run("——基于 SeekDB 的智能商品与库存管理系统")
set_run_font(run, HEAD_FONT, 16, bold=False, color=BRAND)
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(4)
run = p.add_run("题目四 · 方向 B：商品语义搜索")
set_run_font(run, BODY_FONT, 11, color=MUTED)

# Decorative line
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(18)
p.paragraph_format.space_after = Pt(20)
pPr = p._p.get_or_add_pPr()
pBdr = OxmlElement("w:pBdr")
bottom = OxmlElement("w:bottom")
bottom.set(qn("w:val"), "single")
bottom.set(qn("w:sz"), "10")
bottom.set(qn("w:space"), "1")
bottom.set(qn("w:color"), "2563EB")
pBdr.append(bottom)
pPr.append(pBdr)

for _ in range(3):
    doc.add_paragraph()

for member in ("成员A", "成员B", "成员C"):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(0)
    run = p.add_run(f"{member}    ______学院    ______专业    ______班")
    set_run_font(run, BODY_FONT, 10.5, color=INK)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(8)
    run = p.add_run("姓名：________        学号：________")
    set_run_font(run, BODY_FONT, 10.5, color=INK)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(20)
run = p.add_run("组号：________        任课教师：赵鸿尧        助教：________")
set_run_font(run, BODY_FONT, 11, color=INK)

for _ in range(4):
    doc.add_paragraph()
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = p.add_run("2026 年 11 月")
set_run_font(run, BODY_FONT, 12, color=INK)

# Abstract / TOC section ---------------------------------------------------
sec2 = doc.add_section(WD_SECTION.NEW_PAGE)
sec2.left_margin = Cm(2.8)
sec2.right_margin = Cm(2.3)
sec2.top_margin = Cm(2.4)
sec2.bottom_margin = Cm(2.2)
sec2.footer.is_linked_to_previous = False
sec2.header.is_linked_to_previous = False

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(6)
run = p.add_run("摘  要")
set_run_font(run, HEAD_FONT, 18, bold=True, color=INK)
body(
    "针对小型零售与仓储场景中商品档案、供应商、采购入库、销售出库和库存流水相互割裂，"
    "库存变更缺少可追溯性，传统关键词检索又难以表达“适合宿舍使用的便携小台灯”这类场景化需求的问题，"
    "本文设计并实现了一个以关系数据库为主体、以 SeekDB 向量检索为增强的智能商品与库存管理系统——智汇仓。"
)
body(
    "系统采用 B/S 架构，使用 Flask 提供页面与 JSON 接口，使用 SeekDB 嵌入式数据库保存业务数据和 512 维商品向量。"
    "数据库包含用户、分类、供应商、商品、采购单、采购明细、库存流水、检索日志和审计日志 9 张表，"
    "并通过主键、外键、唯一约束、CHECK 约束、索引和视图保证数据质量。系统划分管理员、仓库操作员、查询用户三类角色，"
    "在路由层和业务层同时实施权限校验；采购入库与销售出库均使用事务和 SELECT ... FOR UPDATE 行锁，"
    "保证库存、流水和审计记录的一致性，并通过并发测试验证不会超卖。"
)
body(
    "智能功能方面，系统使用 BAAI/bge-small-zh-v1.5 中文模型将商品标题与简介编码为 512 维归一化向量，"
    "写入 SeekDB 的 products.embedding 列并建立 HNSW 向量索引；用户输入自然语言后，系统在 SQL 中联合"
    "商品、分类、供应商和在售状态进行 Top-K 召回，结果同时展示价格、库存、分类和相似度。"
    "商品新增、修改时在同一事务中重建向量，下架或删除后通过 status 条件立即从检索结果中排除。"
    "测试结果表明，14 个集成测试全部通过，5 组典型中文查询的期望商品均进入 Top-5，"
    "并发出库测试严格保持“一成功、一失败”，验证了系统在业务正确性、权限隔离和语义检索方面的可行性。"
)
p = doc.add_paragraph()
p.paragraph_format.first_line_indent = None
p.paragraph_format.space_before = Pt(10)
run = p.add_run("关键词：")
set_run_font(run, BODY_FONT, 12, bold=True, color=INK)
run = p.add_run("数据库应用；SeekDB；向量检索；库存管理；事务；RBAC；BGE")
set_run_font(run, BODY_FONT, 12, color=INK)

doc.add_page_break()
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = p.add_run("目  录")
set_run_font(run, HEAD_FONT, 18, bold=True, color=INK)
add_toc(doc)
add_update_fields(doc)

# Body section -------------------------------------------------------------
sec3 = doc.add_section(WD_SECTION.NEW_PAGE)
sec3.left_margin = Cm(2.8)
sec3.right_margin = Cm(2.3)
sec3.top_margin = Cm(2.4)
sec3.bottom_margin = Cm(2.2)
sec3.footer.is_linked_to_previous = False
sec3.header.is_linked_to_previous = False
p = sec3.header.paragraphs[0]
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = p.add_run("数据库应用系统设计实验报告  ·  智汇仓")
set_run_font(run, BODY_FONT, 9, color=MUTED)
add_page_number(sec3.footer.paragraphs[0])

# Start body page numbering at 1.
pg_num = OxmlElement("w:pgNumType")
pg_num.set(qn("w:start"), "1")
sec3._sectPr.append(pg_num)

# ---------------------------------------------------------------------------
# 1. Platform
# ---------------------------------------------------------------------------
h1("一、系统开发平台", page_break=False)
h2("1.1 开发平台简介")
body(
    "智汇仓采用 B/S（Browser/Server）架构。浏览器负责页面渲染与少量交互增强，Flask 应用负责身份认证、权限判断、"
    "业务校验和事务编排，SeekDB 嵌入式数据库负责关系数据、事务、SQL 查询和向量索引。"
    "选择 B/S 架构的原因是部署简单、跨平台、便于课堂演示和多人同时访问；选择嵌入式 SeekDB 的原因是它同时具备"
    "MySQL 兼容 SQL、ACID 事务和向量检索能力，不需要额外安装 MySQL、Chroma 或 FAISS 服务。"
)
body(
    "系统运行时只启动一个 Python 进程：pylibseekdb 在进程内启动 SeekDB 实例，并通过本地回环 MySQL 端点暴露连接；"
    "PyMySQL 使用该端点执行参数化 SQL。业务表与向量列位于同一个数据库 smart_inventory 中，"
    "因此“商品价格、库存状态”和“语义向量”不会出现跨库同步问题。"
)
table(
    ["层次", "技术/组件", "版本/说明"],
    [
        ["表现层", "HTML5 + CSS3 + 原生 JavaScript", "无前端框架、无 CDN，离线可运行"],
        ["应用层", "Python + Flask + Jinja2", "Flask 3.1.3；工厂模式；蓝图路由"],
        ["数据访问", "PyMySQL + DB-API", "参数化 SQL；DictCursor；事务上下文"],
        ["数据库", "SeekDB 嵌入式", "pylibseekdb 1.4.1.post3；MySQL 兼容协议"],
        ["向量能力", "VECTOR(512) + HNSW（vsag）", "L2 距离；近似检索 + 精确回退"],
        ["Embedding", "BAAI/bge-small-zh-v1.5 ONNX", "512 维；CLS pooling；L2 归一化"],
        ["推理运行时", "ONNX Runtime + tokenizers", "CPU 推理；无需 GPU/API Key"],
        ["实验工具", "pyseekdb 1.4.0.post1", "实验0 Collection API 演示"],
    ],
    [3.0, 6.0, 7.0],
    "系统技术栈",
)
h2("1.2 开发语言与框架")
body(
    "后端使用 Python 3.12。Python 的生态适合快速实现数据库访问、中文文本处理和 Web 页面；"
    "Flask 轻量、路由清晰，便于把权限、CSRF、事务和异常处理写成可检查的函数。"
    "前端使用 Jinja2 服务端渲染，配合少量原生 JavaScript 完成采购单动态行、出库库存预览、确认对话框等交互，"
    "不依赖 Node.js、npm 或外部 CDN，符合课程实验室离线环境的要求。"
)
body(
    "数据库访问没有使用 ORM。原因是本实验需要展示 SQL 建表、JOIN、聚合、索引、事务和行锁；"
    "手写参数化 SQL 能让这些数据库能力在代码中直接可见，也便于在报告中逐条解释。"
)
h2("1.3 开发工具")
body(
    "开发与调试使用 Visual Studio Code、PowerShell 7、Python venv、Graphviz 和 Microsoft Word。"
    "VS Code 用于 Python/HTML/CSS 编辑与断点调试；PowerShell 用于启动嵌入式数据库、运行测试和导出报告；"
    "Graphviz 用于绘制 ER 图、架构图和事务流程图；Word 用于按课程模板排版并更新目录、导出 PDF。"
    "系统截图使用 Playwright 驱动本机 Microsoft Edge 无头浏览器生成，保证截图来自实际运行页面而不是设计稿。"
)
h2("1.4 数据库")
body(
    "SeekDB 是面向 AI 应用的关系型数据库，兼容 MySQL 协议，同时支持向量、全文和标量过滤。"
    "本系统使用其嵌入式模式：数据目录为 instance/seekdb_data，首次运行 init_db.py 时创建数据库和表；"
    "之后 Flask 进程通过 pylibseekdb 启动实例，再用 PyMySQL 连接本地端点。"
    "商品表采用 ORGANIZATION = HEAP，并为 embedding 列建立 HNSW 向量索引，距离度量为 L2。"
)
body(
    "需要特别说明的是：SeekDB 的 Collection API（pyseekdb）适合快速体验向量检索，但本系统需要关系表、JOIN、"
    "外键和事务，因此生产代码使用 SQL 访问方式；Collection API 仅在实验0的独立脚本中演示。"
    "这样既完成了课程实验0/3，也满足综合应用“不能用 Collection metadata 代替关系模式”的要求。"
)
h2("1.5 操作系统与运行环境")
table(
    ["项目", "配置"],
    [
        ["操作系统", "Windows 11（24H2）；同时兼容 Ubuntu 24.04 / WSL2"],
        ["Python", "3.12.14（pylibseekdb 原生轮子要求 3.12）"],
        ["CPU/内存", "x86_64，16 GB RAM；纯 CPU 推理"],
        ["浏览器", "Microsoft Edge / Chrome，1440×1000 截图"],
        ["数据库目录", "instance/seekdb_data（运行时生成，不进入版本库）"],
        ["模型目录", "models/bge-small-zh-v1.5（约 95 MB ONNX）"],
        ["启动方式", "python init_db.py → python run.py"],
    ],
    [4.0, 12.0],
    "运行环境",
)

# ---------------------------------------------------------------------------
# 2. Planning
# ---------------------------------------------------------------------------
h1("二、数据库规划")
h2("2.1 任务陈述")
body(
    "小型商店、校园文创店和宿舍用品店通常使用 Excel 或简单的进销存软件管理商品。"
    "当商品数量增加、供应商变多、采购和零售交错发生时，常见问题包括：库存数量与流水对不上、"
    "重复入库或重复出库、低库存没有提醒、成本价被普通查询用户看到、历史操作无法追责，"
    "以及顾客只能用商品名中的关键词搜索，难以表达“适合宿舍使用的便携小台灯”这类场景需求。"
)
body(
    "本系统以“智汇仓”为业务背景，面向一个小型零售仓库，管理 6 个分类、40 款商品、7 家供应商和 3 类用户。"
    "系统以商品和库存为核心，覆盖商品档案、供应商、采购入库、销售出库、库存流水、统计报表和审计；"
    "在此基础上增加中文语义找货，让用户用自然语言描述需求，系统返回与业务数据实时关联的商品。"
)
h2("2.2 任务目标")
table(
    ["目标类别", "具体目标", "验收方式"],
    [
        ["业务目标", "完成商品、供应商、采购入库、销售出库、库存流水的完整闭环", "页面可操作，数据库数据实际变化"],
        ["数据目标", "至少 3 张关联业务表；主键、外键、唯一、CHECK、索引齐全", "schema.sql + ER 图 + 数据字典"],
        ["事务目标", "入库、出库多步骤操作保持一致；并发不超卖", "事务测试 + 双线程并发测试"],
        ["权限目标", "管理员/操作员/查询用户三类角色；服务端校验", "越权访问返回 403；viewer 看不到成本价"],
        ["智能目标", "中文自然语言检索；结果关联价格、库存、分类、状态", "5 组查询 Top-5 命中；页面截图"],
        ["工程目标", "可重复初始化、可测试、可演示、有运行说明", "init_db.py + 14 个测试 + README"],
    ],
    [3.0, 9.0, 4.5],
    "任务目标与验收方式",
)
h2("2.3 选题依据与范围")
body(
    "在四个参考题目中，本组选择题目四“智能商品与库存管理系统”的方向 B（商品语义搜索）。"
    "原因有三点：第一，商品、供应商、入库、出库和流水天然构成多表关联和事务场景，能够覆盖数据库课程的核心知识点；"
    "第二，商品标题和简介是天然的中文文本，适合用 BGE + SeekDB 做语义检索，不需要收集和训练图像模型；"
    "第三，商品图片、价格、库存等数据可以合法地自行构造，不涉及真实用户隐私或电商平台反爬。"
)
body(
    "系统边界内的功能包括：登录与角色、商品档案、供应商档案、采购单与入库、销售出库、库存流水、低库存预警、"
    "统计报表、语义找货、审计日志。边界外不实现：在线支付、物流跟踪、真实电商下单、退货退款、图片搜索、"
    "大模型生成式问答。这样可以把精力集中在数据库设计、事务一致性、权限和向量检索的工程落地上。"
)
h2("2.4 SeekDB 基础实验与教程完成情况")
h3("2.4.1 实验0：环境配置与向量入门")
body(
    "阶段一完成了实验0：使用 pyseekdb 的 AdminClient 创建数据库，使用 Client 创建 3 维 Collection，"
    "写入 apple/banana/database 三条人工向量，完成 add、query、update、delete、get 和 count。"
    "实验结果如下表，完整输出见 docs/lab0_output.txt。"
)
table(
    ["检查项", "实验结果"],
    [
        ["Collection 向量维度", "3"],
        ["Embedding Function", "None（显式传入向量）"],
        ["初始数据数量", "3"],
        ["查询 [1,0,0]", "apple 距离 0.0000；banana 距离 0.0707；database 距离 1.4142"],
        ["update", "apple 的 metadata.score 从 95 改为 100"],
        ["delete", "删除 database 后数量为 2，最终 ids 为 apple、banana"],
    ],
    [5.0, 11.0],
    "实验0 结果",
)
h3("2.4.2 实验3：完整教程复现")
body(
    "阶段二选择实验3（中文语义查询），并按指导书 00 → 09 的顺序完整复现，而不是只做一个“相似商品”页面。"
    "实验使用指导书提供的 20 个 Query、100 个 Passage：每个 Query 有 2 个 Gold，共 40 个相关关系；"
    "100 个 Passage 按五种角色各 20 条：gold_primary、gold_paraphrase、hard_negative、topic_negative、easy_negative；"
    "每个 Query 另有 Original、Colloquial、Semantic Rewrite 三种表达，共 60 次检索。"
)
table(
    ["检查项", "实验结果"],
    [
        ["Query / Passage", "20 / 100"],
        ["每个 Query 的 Gold", "2（40 个相关关系）"],
        ["Passage 角色", "5 种，各 20 条"],
        ["Query 表达", "3 种，共 60 次检索"],
        ["向量模型", "BAAI/bge-small-zh-v1.5，512 维，L2 归一化"],
        ["向量数据库", "pyseekdb Collection + HNSW（L2）"],
        ["脚本", "labs/experiment3/00_check_env.py — 09_final_summary.py"],
        ["完整输出", "docs/experiment3_output.txt；docs/experiment3_summary.md"],
    ],
    [4.0, 11.5],
    "实验3 数据集与实现",
    font_size=8.3,
)
body(
    "实现说明：指导书用 sentence-transformers + PyTorch 加载 BGE；本项目用 ONNX Runtime 加载同一个 "
    "BAAI/bge-small-zh-v1.5 模型，以避免 2 GB 的 PyTorch 依赖。模型、512 维、Query Instruction、L2 归一化完全一致；"
    "步骤 01 得到的余弦值与指导书实机结果相同（A=0.560069，B=0.621312，C=0.586808，D=0.388207），"
    "因此后续指标与指导书口径可比。"
)
code(
    "cd smart_inventory\n"
    "python labs/experiment3/run_all.py",
    title="一键复现实验3（00 → 09）",
)
h3("2.4.3 关键概念与步骤 01")
body(
    "Gold Passage 是人工认为真正满足 Query 意图的文本；Qrels 是 Query 与 Gold 的标准答案表。"
    "Hard Negative 是“主题和词汇都很像、但并不真正回答”的文本。以 q001 为例：Gold p001_1 讲“忘记密码后如何验证手机并重设”，"
    "Gold p001_2 是同一意图的改写；Hard Negative p001_3 讲“登录密码至少 8 位”，词面高度重合但不解决“忘记密码”；"
    "topic_negative p001_4 讲“密码错误多次被锁定”，easy_negative p001_5 讲“上传头像”，二者与 Query 主题更远。"
)
body(
    "步骤 01 不接数据库，只用 BGE 看四条 Passage 的向量距离。Query 是“我忘记登录密码了，应该怎么办？”，"
    "人工认为最正确的 A 是“通过绑定手机号验证身份后重新设置”，但实际 Top-1 是 B“登录密码至少需要 8 位字符”。"
    "原因是 B 直接包含“登录密码”这一强词面/主题信号，而 A 用“遗失账户口令”表达同一意图；"
    "Embedding Retriever 只做语义近邻，不做阅读理解，所以 Hard Negative 会排得很高。"
)
table(
    ["编号", "内容摘要", "Cosine", "L2", "人工判断"],
    [
        ["A", "遗失账户口令，验证手机后重设", "0.560069", "0.938009", "最正确"],
        ["B", "登录密码至少 8 位字符", "0.621312", "0.870273", "Hard Negative"],
        ["C", "连续输错密码可能被锁定", "0.586808", "0.909057", "Topic Negative"],
        ["D", "个人资料页上传头像", "0.388207", "1.106159", "Easy Negative"],
    ],
    [1.8, 5.8, 2.6, 2.6, 2.5],
    "步骤 01 的 BGE 余弦与 L2",
    font_size=8.2,
)
body(
    "由于所有向量都做了 L2 归一化，||q||≈||d||≈1，因此 ||q-d||² = 2 - 2·cos(q,d)，"
    "Cosine 越大等价于 L2 越小。表中 Cosine 排序与 L2 排序完全一致，验证了这一关系，也说明 SeekDB 用 L2 距离排序与余弦排序等价。"
)
h3("2.4.4 Original Query 的整体指标")
table(
    ["指标", "结果", "解释"],
    [
        ["Recall@1", "0.5000", "每个 Query 有 2 个 Gold，Top-1 最多命中 1 个，0.5 是理论上限，不是“只有一半成功”"],
        ["Recall@3", "0.9750", "40 个 Gold 中仅 1 个未进入 Top-3"],
        ["Recall@5", "1.0000", "40 个 Gold 全部进入 Top-5"],
        ["Hit@1", "1.0000", "20/20 个 Query 的 Top-1 至少有一个 Gold"],
        ["MRR@10", "1.0000", "20/20 个 Query 的第一个 Gold 都是 Rank 1"],
        ["Hard Negative", "19/20 进入 Top-10", "平均排名 4.63；没有一个排在首个 Gold 之前"],
        ["检索耗时", "平均 1.305 ms", "20 次 Top-10 检索总耗时 0.0261 s（本机记录，不作规模结论）"],
    ],
    [3.2, 4.0, 8.3],
    "Original Query 的 SeekDB 检索指标",
    font_size=8.2,
)
body(
    "这组数据说明：在当前人工小数据集上，SeekDB + BGE 的召回已经很好，但 Recall@1 的上限仍是 0.5；"
    "同时 19/20 个 Hard Negative 进入 Top-10，说明“相关候选”与“最终答案”不是一回事。"
    "因此不能只看 Top-1，也不能用一个固定的 Cosine 阈值断言“相关/不相关”。"
)
h3("2.4.5 Query 改写鲁棒性")
table(
    ["指标", "Original", "Colloquial", "Semantic Rewrite"],
    [
        ["Recall@1", "0.5000", "0.5000", "0.4000"],
        ["Recall@3", "0.9750", "0.9500", "0.9500"],
        ["Recall@5", "1.0000", "0.9750", "1.0000"],
        ["Hit@1", "1.0000", "1.0000", "0.8000"],
        ["Hit@3", "1.0000", "1.0000", "1.0000"],
        ["MRR@10", "1.0000", "1.0000", "0.9000"],
    ],
    [4.2, 3.4, 3.4, 4.0],
    "三种 Query 表达的检索指标",
    font_size=8.4,
)
body(
    "Semantic Rewrite 的 Hit@1 从 1.0 降到 0.8，MRR 从 1.0 降到 0.9，但 Recall@5 仍为 1.0。"
    "这说明改写主要造成“排名下降”，而不是“完全召回失败”；到 Top-3 时所有改写 Query 至少命中一个 Gold，"
    "到 Top-5 时两个 Gold 全部找回。对业务系统而言，可以把 Top-K 结果交给用户或后续重排，而不是只返回 Top-1。"
)
h3("2.4.6 错误案例与词面基线")
body(
    "Semantic Rewrite 中有 4 个 Top-1 错误（q001、q004、q005、q016），错误 Top-1 的角色分布为 gold_primary 1 个、"
    "gold_paraphrase 1 个、hard_negative 2 个。最典型的是 q016：“已经安排好的门诊就诊无法按时参加，应通过什么方式撤销预约？”"
    "语义检索的 Top-1 是 Hard Negative p016_3“门诊预约成功后可以在预约记录中查看就诊时间和科室”，"
    "它与“预约/门诊”高度相似，但没有回答“如何撤销”；真正的 Gold 排第 2。"
    "在词面 TF-IDF 基线中，q016 的 Gold 反而是 Rank 1，这是“语义检索不总优于词面检索”的重要反例。"
)
table(
    ["Variant / 指标", "Lexical TF-IDF", "Semantic", "差值（S-L）"],
    [
        ["Original Recall@3", "0.6750", "0.9750", "+0.3000"],
        ["Original Hit@1", "0.6000", "1.0000", "+0.4000"],
        ["Original MRR@10", "0.7458", "1.0000", "+0.2542"],
        ["Colloquial Recall@5", "0.5500", "0.9750", "+0.4250"],
        ["Colloquial Hit@1", "0.6000", "1.0000", "+0.4000"],
        ["Colloquial MRR@10", "0.6493", "1.0000", "+0.3507"],
        ["Semantic Rewrite Recall@5", "0.7750", "1.0000", "+0.2250"],
        ["Semantic Rewrite Hit@1", "0.7500", "0.8000", "+0.0500"],
        ["Semantic Rewrite MRR@10", "0.8583", "0.9000", "+0.0417"],
    ],
    [5.2, 3.4, 3.2, 3.0],
    "Character 2/3-gram TF-IDF 与 Semantic Search 对照",
    font_size=8.2,
)
body(
    "60 个 Query 变体中，Semantic 的第一个 Gold 排名更好 19 次，Lexical 更好 1 次，相同 40 次；"
    "Semantic 独有 Top-1 成功 18 次，Lexical 独有 1 次。典型优势是 q003 Colloquial“东西刚到手但我不想要了，怎么退回去？”："
    "词面 Top-10 没有 Gold，而 Semantic 的第一个 Gold 是 Rank 1；q007 Colloquial 中 Lexical 的第一个 Gold 仅排 Rank 9，"
    "Semantic 为 Rank 1。"
)
h3("2.4.7 与综合系统的关系")
body(
    "实验3验证了“BGE 512 维向量 + Query Instruction + L2 归一化 + HNSW/Top-K”的方法；综合系统把同一套方法应用到 40 款商品的标题和简介上，"
    "并在 SQL 中联合分类、供应商、价格、库存和在售状态，使检索结果回到真实业务数据。"
    "实验3的指标回答“语义检索本身效果如何”，综合系统回答“如何把语义检索嵌入一个有权限、有事务、有库存的业务系统”。"
)
table(
    ["自然语言查询（综合系统应用）", "Top-1 商品", "L2", "余弦"],
    [
        ["适合宿舍使用的便携小台灯", "DORM-001 轻量折叠护眼台灯", "0.8355", "65.1%"],
        ["给手机和电脑一起快充的充电头", "DIGI-001 65W 氮化镓充电器", "0.8107", "67.1%"],
        ["久坐腰疼，想买个靠垫", "CARE-002 人体工学腰靠", "0.8022", "67.8%"],
        ["清理床单和外套上的头发", "CLEAN-001 可撕粘毛滚筒", "0.9828", "51.7%"],
        ["冬天在宿舍随时喝热水", "KITCH-005 恒温马克杯", "0.9448", "55.4%"],
    ],
    [5.4, 5.7, 2.2, 2.1],
    "实验3方法在综合系统中的 5 组应用查询",
    font_size=8.2,
)
note(
    "说明：综合系统首次查询包含 ONNX 模型加载，耗时约 839 ms；模型加载后单次查询约 35–58 ms。"
    "余弦换算是归一化向量上的 1 - d²/2，只用于排序参考，不是概率。"
)

# ---------------------------------------------------------------------------
# 3. System definition
# ---------------------------------------------------------------------------
h1("三、系统定义")
h2("3.1 系统边界")
body(
    "智汇仓是一个单仓库、单租户的商品与库存管理系统。系统接收三类用户的浏览器请求，"
    "内部调用 SeekDB 完成关系数据读写和向量检索，调用本地 BGE ONNX 模型完成文本向量化；"
    "不调用外部大模型、支付平台或物流平台。系统的上下文边界如下表所示。"
)
table(
    ["边界", "内容"],
    [
        ["系统内部", "登录认证、角色权限、商品、供应商、采购入库、销售出库、库存流水、低库存预警、统计报表、语义找货、审计"],
        ["系统外部实体", "管理员、仓库操作员、查询用户、供应商（仅作为档案数据，不开放供应商登录）"],
        ["外部系统/组件", "SeekDB 嵌入式数据库、BGE ONNX 模型、浏览器"],
        ["明确不包含", "在线支付、物流、真实电商下单、退货退款、图片搜索、生成式问答、多仓库调拨"],
    ],
    [4.0, 12.0],
    "系统边界",
)
body(
    "系统与外部的主要数据流是：用户提交表单或查询 → Flask 校验身份与参数 → service 层执行事务或检索 → "
    "SeekDB 返回关系数据/向量距离 → Jinja2 渲染页面；同时把登录、商品变更、入库、出库写入审计日志，"
    "把语义查询写入检索日志。"
)
h2("3.2 用户视图")
body(
    "不同角色看到的页面、可执行的操作和可访问的数据不同。下表从“目标—可见数据—可执行操作”三个角度描述用户视图。"
)
table(
    ["角色", "业务目标", "可见数据", "可执行操作"],
    [
        ["管理员 admin", "维护商品与供应商，监督库存和权限", "全部商品、成本价、供应商、采购单、流水、报表、审计", "商品增删改、供应商维护、入库/出库、查看审计"],
        ["仓库操作员 operator", "完成日常收货、发货和库存核对", "商品、库存、供应商、采购单、流水、报表；不可维护商品档案", "创建采购单、确认入库、销售出库、查看报表"],
        ["查询用户 viewer", "浏览公开商品，用自然语言找货", "仅在售商品的名称、价格、库存状态、分类、简介；无成本价、无流水", "浏览、语义检索、查看商品详情"],
    ],
    [3.0, 5.0, 6.0, 5.0],
    "用户视图",
)
body(
    "权限实现采用“前端隐藏 + 路由装饰器 + service 层复核 + 数据库约束”四层防护。"
    "例如 viewer 访问 /products/new 时，路由层的 admin_required 会直接返回 403；"
    "即使绕过前端直接 POST /outbound，service 层的 _require_staff 仍会拒绝；"
    "数据库的商品库存 CHECK、外键和唯一索引则防止非法数据落库。"
)

h2("3.3 主要业务流程")
body("系统包含四条主流程，它们把用户、商品、供应商、库存和检索日志串联起来：")
bullet("**商品档案流程**：管理员新建商品 → 校验 SKU/分类/供应商/价格 → BGE 生成向量 → 商品与向量同一事务落库 → 上架；修改商品时重建向量，下架时保留历史但过滤检索。")
bullet("**采购入库流程**：操作员选择合作中供应商 → 录入多行商品与数量/进价 → 生成草稿采购单 → 确认入库时锁单、锁商品、加库存、写流水、更新 received_qty、写审计 → 状态改为已入库。")
bullet("**销售出库流程**：操作员选择在售商品 → 输入数量 → 服务端锁定商品行并校验库存 → 扣减库存、写 sale 流水、写审计 → 返回出库单号；库存不足则回滚。")
bullet("**语义找货流程**：用户输入自然语言 → BGE 编码为查询向量 → SeekDB 在在售商品向量上召回 Top-K → JOIN 分类/供应商/实时库存 → 页面展示价格、库存、相似度和排名标签 → 写检索日志。")

# ---------------------------------------------------------------------------
# 4. Requirements
# ---------------------------------------------------------------------------
h1("四、需求分析")
h2("4.1 用户需求说明")
h3("4.1.1 数据需求")
body(
    "系统需要长期保存用户、分类、供应商、商品、采购单、采购明细、库存流水、检索日志和审计日志九类数据。"
    "商品是核心实体，库存是商品的状态属性，库存流水是每次变化的证据；采购单与采购明细是一对多关系，"
    "商品与分类、供应商是多对一关系。主要数据需求如下表。"
)
table(
    ["数据对象", "主要数据项", "数据量/增长", "来源"],
    [
        ["用户", "用户名、密码哈希、显示名、角色、状态", "3 个演示账号，变化少", "管理员初始化/维护"],
        ["分类", "名称、图标、排序", "6 条，基本固定", "系统初始化"],
        ["供应商", "编码、名称、联系人、电话、邮箱、地址、状态", "7 条，低频增长", "管理员维护"],
        ["商品", "SKU、名称、分类、供应商、售价、成本价、库存、安全库存、简介、图片、状态、向量", "40 条演示数据；实际可扩展到万级", "管理员维护"],
        ["采购单/明细", "单号、供应商、状态、金额、商品、数量、进价、已入库量", "每月数十张", "操作员创建"],
        ["库存流水", "商品、类型、数量、before/after、单号、操作人、时间", "随出入库线性增长", "入库/出库自动写入"],
        ["检索日志", "用户、查询文本、结果数、Top1、耗时", "随检索增长", "语义检索自动写入"],
        ["审计日志", "用户、动作、对象、详情、IP、时间", "随关键操作增长", "业务事务内写入"],
    ],
    [3.0, 7.0, 4.0, 3.0],
    "主要数据需求",
)
body(
    "商品简介是语义检索的主要文本来源。为了让检索覆盖使用场景，简介不只写参数，还写“谁在什么场景下使用”。"
    "例如 DORM-001 的简介包含“宿舍书桌、床头阅读、停电应急”，DIGI-001 包含“笔记本、平板、手机快充、出差旅行”。"
    "这些自然语言描述会与商品名一起被编码为向量。"
)
h3("4.1.2 事务需求")
table(
    ["编号", "事务", "一致性要求", "频率"],
    [
        ["T1", "登录", "用户名/密码校验；失败写审计；成功后重建会话", "每次登录"],
        ["T2", "创建/修改商品", "商品行与 embedding、审计日志同一事务；SKU 唯一", "低频"],
        ["T3", "创建采购单", "采购单头 + 多行明细同一事务；金额由明细计算", "中频"],
        ["T4", "确认入库", "采购单状态、商品库存、采购明细 received_qty、库存流水、审计同时成功或同时回滚", "中频"],
        ["T5", "销售出库", "锁定商品行、校验库存、扣减、写流水、写审计同一事务", "高频"],
        ["T6", "下架商品", "库存必须为 0；状态改为 off_sale；检索立即不可见", "低频"],
        ["T7", "语义检索", "读取在售商品 + 向量 Top-K + 写检索日志；日志失败不影响结果", "高频"],
    ],
    [2.0, 3.0, 9.0, 2.0],
    "事务需求",
)
body(
    "其中 T4 和 T5 是最需要保证一致性的场景。T4 涉及一张采购单、多个商品和多条流水；"
    "T5 涉及库存扣减与流水写入。系统统一使用 PyMySQL 的非自动提交连接，"
    "通过 db.transaction() 上下文管理器在异常时 rollback，正常时 commit。"
)
h2("4.2 系统需求说明")
table(
    ["编号", "功能需求", "对应页面/接口"],
    [
        ["FR-01", "用户登录、退出、会话保持；停用账号拒绝登录", "/login、/logout"],
        ["FR-02", "管理员维护商品档案；SKU 唯一；上下架；自动重建向量", "/products/new、/products/<id>/edit"],
        ["FR-03", "按名称、SKU、分类、供应商、价格、库存状态筛选商品", "/products"],
        ["FR-04", "管理员维护供应商；停用前检查草稿采购单", "/suppliers"],
        ["FR-05", "操作员创建采购单（多行明细）并确认入库", "/inbound"],
        ["FR-06", "操作员销售出库；库存不足拒绝；写流水", "/outbound"],
        ["FR-07", "查看库存流水，按商品/单号/类型/日期筛选", "/movements"],
        ["FR-08", "统计分类库存、库存成本、月度出入库、供应商采购、出库 Top 8", "/reports"],
        ["FR-09", "自然语言语义检索；结果展示价格、库存、分类、相似度", "/search、/api/search"],
        ["FR-10", "关键操作写审计日志；管理员查看", "/audit"],
    ],
    [2.2, 9.4, 4.0],
    "功能需求",
)
table(
    ["类别", "非功能需求", "实现/验证"],
    [
        ["性能", "热查询（BGE 已加载）单次语义检索 < 500 ms；页面查询 < 200 ms", "实测 35–58 ms（5 组查询）；40 条商品规模"],
        ["安全", "密码加盐哈希；CSRF；SQL 参数化；角色权限；成本价隔离", "PBKDF2-SHA256 26 万次；测试 21/20"],
        ["可靠性", "事务异常回滚；重复入库/超卖被拒绝；数据库 CHECK 兜底", "测试 10/13；CHECK 约束"],
        ["可维护性", "分层：routes/services/db/embeddings；配置可用环境变量覆盖", "代码目录；README"],
        ["可移植性", "Windows 与 Ubuntu 24.04 均可运行；无外部 API 依赖", "requirements + 离线模型"],
        ["可用性", "中文界面；错误提示可读；移动端响应式", "截图；CSS 断点"],
    ],
    [2.0, 9.0, 7.0],
    "非功能需求",
)
h2("4.3 业务规则与异常")
table(
    ["编号", "业务规则/异常", "系统处理", "数据库兜底"],
    [
        ["BR-01", "库存不能为负", "出库前校验；库存不足返回 409", "CHECK (stock >= 0)"],
        ["BR-02", "SKU 唯一", "创建/修改前查询；冲突提示", "UNIQUE (sku)"],
        ["BR-03", "采购单只能入库一次", "SELECT ... FOR UPDATE + 状态检查", "status + received_qty 约束"],
        ["BR-04", "只有合作中供应商可以创建采购单", "service 校验 status='active'", "外键 + 状态字段"],
        ["BR-05", "查询用户不能看成本价", "SQL 中不查询 cost_price 或返回 NULL", "最小权限账号/应用层"],
        ["BR-06", "下架商品不出现在公开检索", "语义 SQL 固定 status='on_sale'", "status 索引"],
        ["BR-07", "有库存的商品不能直接删除/下架", "service 检查 stock > 0", "CHECK + 业务规则"],
        ["BR-08", "重复 SKU/供应商编码", "捕获 1062，返回字段错误", "唯一索引"],
        ["BR-09", "未登录/无权限/CSRF 失败", "302/403/400，统一错误页", "服务端会话"],
        ["BR-10", "向量模型不可用", "503 + 明确提示；不写入半成品商品", "embedding 允许 NULL，但业务拒绝"],
    ],
    [2.0, 6.0, 6.8, 3.2],
    "业务规则与异常",
)

# ---------------------------------------------------------------------------
# 5. Logical design
# ---------------------------------------------------------------------------
h1("五、数据库逻辑设计")
h2("5.1 E-R 图（概念设计）")
body(
    "E-R 图（Entity-Relationship Diagram，实体-联系图）是数据库概念设计的工具：矩形表示实体，菱形表示实体间的联系，"
    "连线上的 1 和 N 表示联系的基数；标准 Chen 记法还用椭圆表示属性。为在 A4 页面内保持清晰，"
    "本图把主键和少量关键属性直接列在实体框中，完整字段见 5.2 数据字典。"
    "图中聚焦采购、入库、出库和库存这条核心业务线。"
)
figure(FIG / "er_conceptual.png", "智汇仓核心业务 E-R 图（实体—联系图，1:N）", width_cm=13.8)
body(
    "核心关系说明：一个分类包含多个商品；一个供应商供应多个商品，也可以有多张采购单；"
    "一个用户可以创建多张采购单、登记多条库存流水；一张采购单包含多条采购明细，每条明细对应一个商品；"
    "一个商品可以产生多条库存流水。商品与分类、供应商之间是多对一；采购单与采购明细、商品与采购明细之间是一对多；"
    "采购明细对 (order_id, product_id) 建立唯一约束，避免同一张采购单重复录入同一商品。"
)
body(
    "为避免概念图拥挤，检索日志 search_logs 和审计日志 audit_logs 这两个操作留痕实体未画入图 1："
    "它们都按用户维度记录 1:N 关系；search_logs.top_product_id 可选关联商品；"
    "audit_logs.entity_id 是多态引用，不设外键。9 张表的全部字段、外键和物理关联见图 2 及 5.2 数据字典。"
    "另外，采购入库会写 stock_movements（ref_type='purchase'、ref_id=采购单 id），但 ref_id 是多态引用"
    "（也可能指向期初/销售），未建外键，故图中未画这条逻辑联系。"
)
h2("5.2 数据字典")
body(
    "下面按表给出字段、类型、约束和说明。所有表使用 utf8mb4 字符集；金额使用 DECIMAL，库存使用 INT，"
    "时间使用 DATETIME；状态字段使用 VARCHAR + CHECK，原因是当前 SeekDB 版本对 ENUM 索引扫描存在兼容性问题，"
    "VARCHAR 更稳定，同时保留可读性。"
)
DATA_DICT = [
    ("users 用户表", [
        ("id", "INT", "PK，AUTO_INCREMENT", "用户主键"),
        ("username", "VARCHAR(50)", "NOT NULL，UNIQUE", "登录名"),
        ("password_hash", "VARCHAR(255)", "NOT NULL", "PBKDF2-SHA256 哈希"),
        ("display_name", "VARCHAR(50)", "NOT NULL", "显示姓名"),
        ("role", "VARCHAR(16)", "NOT NULL，CHECK", "admin/operator/viewer"),
        ("is_active", "TINYINT(1)", "NOT NULL，CHECK", "1 启用，0 停用"),
        ("created_at", "DATETIME", "DEFAULT CURRENT_TIMESTAMP", "创建时间"),
    ]),
    ("categories 分类表", [
        ("id", "INT", "PK，AUTO_INCREMENT", "分类主键"),
        ("name", "VARCHAR(50)", "NOT NULL，UNIQUE", "分类名称"),
        ("icon", "VARCHAR(20)", "NULL", "分类图标"),
        ("sort_order", "INT", "NOT NULL DEFAULT 0", "排序号"),
    ]),
    ("suppliers 供应商表", [
        ("id", "INT", "PK，AUTO_INCREMENT", "供应商主键"),
        ("code", "VARCHAR(20)", "NOT NULL，UNIQUE", "供应商编码"),
        ("name", "VARCHAR(100)", "NOT NULL", "公司名称"),
        ("contact_name", "VARCHAR(50)", "NULL", "联系人"),
        ("phone", "VARCHAR(30)", "NULL", "联系电话"),
        ("email", "VARCHAR(100)", "NULL", "邮箱"),
        ("address", "VARCHAR(200)", "NULL", "地址"),
        ("status", "VARCHAR(16)", "NOT NULL，CHECK", "active/inactive"),
        ("created_at", "DATETIME", "DEFAULT CURRENT_TIMESTAMP", "创建时间"),
    ]),
    ("products 商品表", [
        ("id", "INT", "PK，AUTO_INCREMENT", "商品主键"),
        ("sku", "VARCHAR(32)", "NOT NULL，UNIQUE", "商品编码"),
        ("name", "VARCHAR(120)", "NOT NULL", "商品名称"),
        ("category_id", "INT", "NOT NULL，FK→categories.id", "分类"),
        ("supplier_id", "INT", "NOT NULL，FK→suppliers.id", "主供应商"),
        ("price", "DECIMAL(10,2)", "NOT NULL，CHECK >=0", "销售价"),
        ("cost_price", "DECIMAL(10,2)", "NOT NULL，CHECK >=0", "成本价"),
        ("stock", "INT", "NOT NULL，CHECK >=0", "当前库存"),
        ("safety_stock", "INT", "NOT NULL，CHECK >=0", "安全库存"),
        ("unit", "VARCHAR(16)", "NOT NULL DEFAULT '件'", "计量单位"),
        ("description", "TEXT", "NULL", "商品简介（参与语义向量）"),
        ("image_url", "VARCHAR(255)", "NULL", "商品示意图路径"),
        ("status", "VARCHAR(16)", "NOT NULL，CHECK", "on_sale/off_sale"),
        ("embedding", "VECTOR(512)", "NULL，HNSW INDEX", "BGE 语义向量"),
        ("created_at", "DATETIME", "DEFAULT CURRENT_TIMESTAMP", "创建时间"),
        ("updated_at", "DATETIME", "ON UPDATE CURRENT_TIMESTAMP", "更新时间"),
    ]),
    ("purchase_orders 采购单表", [
        ("id", "INT", "PK，AUTO_INCREMENT", "采购单主键"),
        ("order_no", "VARCHAR(40)", "NOT NULL，UNIQUE", "采购单号"),
        ("supplier_id", "INT", "NOT NULL，FK→suppliers.id", "供应商"),
        ("status", "VARCHAR(16)", "NOT NULL，CHECK", "draft/received/cancelled"),
        ("total_amount", "DECIMAL(12,2)", "NOT NULL，CHECK >=0", "采购金额"),
        ("created_by", "INT", "FK→users.id", "创建人"),
        ("created_at", "DATETIME", "DEFAULT CURRENT_TIMESTAMP", "创建时间"),
        ("received_at", "DATETIME", "NULL", "入库时间"),
        ("remark", "VARCHAR(255)", "NULL", "备注"),
    ]),
    ("purchase_order_items 采购明细表", [
        ("id", "INT", "PK，AUTO_INCREMENT", "明细主键"),
        ("order_id", "INT", "NOT NULL，FK→purchase_orders.id", "所属采购单"),
        ("product_id", "INT", "NOT NULL，FK→products.id", "商品"),
        ("quantity", "INT", "NOT NULL，CHECK >0", "采购数量"),
        ("unit_cost", "DECIMAL(10,2)", "NOT NULL，CHECK >=0", "进价"),
        ("received_qty", "INT", "NOT NULL DEFAULT 0", "已入库数量"),
    ]),
    ("stock_movements 库存流水表", [
        ("id", "BIGINT", "PK，AUTO_INCREMENT", "流水主键"),
        ("product_id", "INT", "NOT NULL，FK→products.id", "商品"),
        ("movement_type", "VARCHAR(8)", "NOT NULL，CHECK", "in/out"),
        ("quantity", "INT", "NOT NULL，CHECK >0", "变动数量"),
        ("before_stock", "INT", "NOT NULL，CHECK >=0", "变动前库存"),
        ("after_stock", "INT", "NOT NULL，CHECK >=0", "变动后库存"),
        ("unit_price", "DECIMAL(10,2)", "NULL", "入库成本/出库售价"),
        ("ref_type", "VARCHAR(16)", "NOT NULL，CHECK", "opening/purchase/sale"),
        ("ref_id", "INT", "NULL", "关联采购单 id"),
        ("order_no", "VARCHAR(40)", "NULL", "业务单号"),
        ("operator_id", "INT", "FK→users.id", "操作人"),
        ("remark", "VARCHAR(255)", "NULL", "备注"),
        ("created_at", "DATETIME", "DEFAULT CURRENT_TIMESTAMP", "发生时间"),
    ]),
    ("search_logs 检索日志表", [
        ("id", "BIGINT", "PK，AUTO_INCREMENT", "日志主键"),
        ("user_id", "INT", "FK→users.id", "检索用户"),
        ("query_text", "VARCHAR(200)", "NOT NULL", "自然语言查询"),
        ("result_count", "INT", "NOT NULL，CHECK >=0", "结果数"),
        ("top_product_id", "INT", "FK→products.id", "Top-1 商品"),
        ("latency_ms", "INT", "NOT NULL，CHECK >=0", "耗时（毫秒）"),
        ("created_at", "DATETIME", "DEFAULT CURRENT_TIMESTAMP", "检索时间"),
    ]),
    ("audit_logs 审计日志表", [
        ("id", "BIGINT", "PK，AUTO_INCREMENT", "日志主键"),
        ("user_id", "INT", "FK→users.id", "操作用户"),
        ("username", "VARCHAR(50)", "NULL", "用户名快照"),
        ("action", "VARCHAR(40)", "NOT NULL", "动作编码"),
        ("entity_type", "VARCHAR(40)", "NULL", "对象类型"),
        ("entity_id", "INT", "NULL", "对象 id"),
        ("detail", "TEXT", "NULL", "详情"),
        ("ip", "VARCHAR(45)", "NULL", "客户端 IP"),
        ("created_at", "DATETIME", "DEFAULT CURRENT_TIMESTAMP", "时间"),
    ]),
]
for title, rows in DATA_DICT:
    table(["字段", "类型", "约束", "说明"], rows, [3.8, 3.0, 4.8, 4.0], title,
          font_size=7.8, header_size=8.0, keep_together=False)
note("注：数据字典中的“FK→”均表示外键；products.embedding 的 HNSW 索引在物理设计中详细说明。")
h2("5.3 关系表")
body(
    "将 E-R 图转换为关系模式，并补充 search_logs、audit_logs 两张操作留痕表后，9 张表的物理字段、"
    "主键、唯一键、外键和 1:N 关联如图 2 所示。主键加下划线标记（此处用 PK 标注），外键用 FK 标注："
)
code(
    "users(PK id, username, password_hash, display_name, role, is_active, created_at)\n"
    "categories(PK id, name, icon, sort_order)\n"
    "suppliers(PK id, code, name, contact_name, phone, email, address, status, created_at)\n"
    "products(PK id, sku, name, FK category_id, FK supplier_id, price, cost_price, stock,\n"
    "         safety_stock, unit, description, image_url, status, embedding, created_at, updated_at)\n"
    "purchase_orders(PK id, order_no, FK supplier_id, status, total_amount, FK created_by,\n"
    "                 created_at, received_at, remark)\n"
    "purchase_order_items(PK id, FK order_id, FK product_id, quantity, unit_cost, received_qty)\n"
    "stock_movements(PK id, FK product_id, movement_type, quantity, before_stock, after_stock,\n"
    "                unit_price, ref_type, ref_id, order_no, FK operator_id, remark, created_at)\n"
    "search_logs(PK id, FK user_id, query_text, result_count, FK top_product_id, latency_ms, created_at)\n"
    "audit_logs(PK id, FK user_id, username, action, entity_type, entity_id, detail, ip, created_at)",
    title="关系模式",
)
body(
    "其中 purchase_order_items 对 (order_id, product_id) 建立唯一约束，避免同一张采购单重复录入同一商品；"
    "stock_movements 的 ref_id 不设外键，因为它可能指向采购单，也可能是期初/销售流水，属于多态引用；"
    "审计日志保留 username 快照，即使用户后来改名，历史记录仍可读。"
)
figure(FIG / "er_diagram.png", "9 张表的物理表间关联图（Crow’s Foot；实线为外键，虚线为日志类弱关联）", width_cm=12.8)
h2("5.4 规范化说明")
body(
    "九张表均满足第三范式（3NF）。以 products 为例，函数依赖为 id → {sku, name, category_id, supplier_id, price, ...}，"
    "sku 是候选键；category_name 和 supplier_name 不存储在 products 中，而是通过外键在查询时 JOIN，"
    "避免“分类改名需要改所有商品行”的传递依赖。purchase_order_items 的主键是 id，"
    "同时 (order_id, product_id) 是候选键，quantity、unit_cost 完全依赖于整个候选键，不存在部分依赖。"
)
body(
    "products.stock 是一个有意保留的“当前状态”字段，理论上可以由 stock_movements 的 after_stock 推导。"
    "保留它的原因有两点：第一，列表、低库存预警和出库校验需要高频读取当前库存，逐次聚合流水代价高；"
    "第二，库存是业务对象的核心状态，配合 CHECK (stock >= 0)、事务和行锁可以保证与流水一致。"
    "为避免“冗余但不一致”，系统在所有库存变更处都同时写 products.stock 和 stock_movements，"
    "并在测试中断言“最后一次流水的 after_stock = products.stock”。"
)

# ---------------------------------------------------------------------------
# 6. Physical design
# ---------------------------------------------------------------------------
h1("六、数据库物理设计")
h2("6.1 索引")
body(
    "索引围绕真实查询设计：商品列表按分类/状态/库存筛选，流水按商品和时间追溯，采购单按状态和供应商汇总，"
    "语义检索按向量距离召回。索引不是越多越好：状态、时间等低选择性列单独建索引收益有限，"
    "因此更多使用组合索引；向量索引的构建和维护成本较高，只在 embedding 列上建立一个 HNSW 索引。"
)
table(
    ["表", "索引", "类型", "设计目的"],
    [
        ["users", "uk_users_username", "UNIQUE", "登录名唯一、登录查询"],
        ["products", "uk_products_sku", "UNIQUE", "SKU 唯一、按 SKU 精确定位"],
        ["products", "idx_products_category", "BTREE", "按分类筛选/分类统计"],
        ["products", "idx_products_supplier", "BTREE", "按供应商筛选"],
        ["products", "idx_products_status_stock", "BTREE", "在售 + 库存预警组合查询"],
        ["products", "idx_products_name", "BTREE", "名称前缀/排序辅助"],
        ["products", "idx_products_vec", "HNSW", "512 维向量的 L2 近似检索"],
        ["purchase_orders", "idx_po_status_created", "BTREE", "按状态查采购单并按时间排序"],
        ["purchase_orders", "idx_po_supplier", "BTREE", "供应商采购汇总"],
        ["purchase_order_items", "uk_poi_order_product", "UNIQUE", "同一采购单商品不重复"],
        ["purchase_order_items", "idx_poi_product", "BTREE", "按商品反查采购明细"],
        ["stock_movements", "idx_mov_product_time", "BTREE", "商品流水按时间倒序"],
        ["stock_movements", "idx_mov_type_time", "BTREE", "按入库/出库统计"],
        ["stock_movements", "idx_mov_order_no", "BTREE", "按业务单号追溯"],
        ["search_logs/audit_logs", "idx_*_time", "BTREE", "按时间查看日志"],
    ],
    [4.5, 4.3, 2.3, 4.5],
    "主要索引",
)
body(
    "HNSW 索引的创建语句为：VECTOR INDEX idx_products_vec (embedding) WITH (DISTANCE = L2, TYPE = hnsw, LIB = vsag)。"
    "商品表使用 ORGANIZATION = HEAP，这是当前 SeekDB 向量索引要求的组织方式。"
    "对于无结构化过滤的纯语义查询，SQL 使用 ORDER BY distance APPROXIMATE 走 HNSW；"
    "带分类、价格、库存等过滤条件时改用精确 ORDER BY distance，避免近似候选集丢失过滤条件。"
    "索引刚批量写入后会有短暂预热，应用检测到空结果或 1210 错误时自动回退精确检索。"
)
h2("6.2 视图")
table(
    ["视图", "作用", "主要字段/口径"],
    [
        ["v_product_stock", "商品 + 分类 + 供应商的统一库存视图", "stock_status、retail_value、cost_value"],
        ["v_low_stock", "低库存/缺货清单", "stock <= safety_stock 的在售商品"],
        ["v_monthly_flow", "月度出入库汇总", "inbound_qty、outbound_qty、金额"],
        ["v_category_stats", "分类维度统计", "SKU 数、库存件数、成本值、预警数"],
        ["v_supplier_stats", "供应商采购汇总", "采购单数、已入库金额、最近入库时间"],
    ],
    [4.0, 7.0, 5.0],
    "只读视图",
)
body(
    "视图的作用是固化统计口径，避免页面各写一遍 SQL 导致口径不一致。例如低库存统一按“库存 <= 安全库存”判断，"
    "分类成本统一按“成本价 × 当前库存”计算。视图只读，业务写入仍然走基表。"
)
h2("6.3 安全机制")
table(
    ["层面", "措施", "说明"],
    [
        ["身份认证", "PBKDF2-SHA256，26 万次迭代，16 字节随机盐", "数据库只存哈希，不存明文"],
        ["会话", "Flask Session，HttpOnly，SameSite=Lax", "登录后 session.clear() 防固定"],
        ["CSRF", "所有 POST 表单带 _csrf_token；服务端比对", "缺失/错误返回 400"],
        ["授权", "admin_required / staff_required / login_required", "路由 + service 双层"],
        ["数据最小化", "viewer 查询不返回 cost_price；SQL 不查成本列", "测试断言页面不含 ¥48.00"],
        ["SQL 注入", "PyMySQL 参数绑定；排序字段白名单", "用户输入不拼 SQL"],
        ["XSS", "Jinja2 自动转义；不渲染用户 HTML", "错误页 safe 仅用于固定文案"],
        ["审计", "登录、商品、入库、出库写 audit_logs", "与业务事务同提交/回滚"],
        ["数据库约束", "主键、外键、唯一、CHECK", "最后一道防线"],
    ],
    [3.0, 7.0, 6.0],
    "安全机制",
)
body(
    "系统没有把权限判断放在前端。前端隐藏按钮只是减少误操作；真正的拒绝发生在 Flask 路由的装饰器和 service 的 "
    "_require_admin/_require_staff 中。数据库层面则通过外键阻止删除被引用的分类/供应商，"
    "通过 CHECK 阻止负库存和负数金额，通过唯一索引阻止重复 SKU/单号。"
)
h2("6.4 其他物理设计")
body(
    "字符集统一为 utf8mb4，支持中文商品名、emoji 分类图标和中文简介；存储引擎方面，业务表使用 InnoDB，"
    "商品表使用 HEAP 以支持 HNSW 索引；金额统一 DECIMAL(10,2) 或 DECIMAL(12,2)，避免浮点误差；"
    "时间统一 DATETIME，默认 CURRENT_TIMESTAMP。"
)
body(
    "备份与恢复方面，SeekDB 提供 seekdb-dump/seekdb-restore 工具，可以把嵌入式数据库导出为 MySQL 兼容 SQL。"
    "课程演示中通过 init_db.py 重建数据；生产环境应定期 dump，并把备份文件放在与数据目录不同的磁盘。"
)

h2("6.5 小结")
body(
    "本章从索引、视图、安全机制和其他物理设计四个方面说明了数据库的物理实现。"
    "索引围绕商品筛选、流水分页、采购汇总和向量检索设计；视图固化统计口径；"
    "安全机制覆盖密码、会话、CSRF、授权、数据最小化和 SQL 注入防护；"
    "存储引擎、字符集、金额/时间类型和备份策略则保证系统可维护。下一章进入应用程序设计。"
)

# ---------------------------------------------------------------------------
# 7. Application design
# ---------------------------------------------------------------------------
h1("七、应用程序设计")
h2("7.1 功能模块")
body(
    "系统采用分层结构：routes 负责 HTTP、Session、CSRF 和页面渲染；services 负责业务规则、SQL 和事务；"
    "db 负责 SeekDB 运行时与 PyMySQL 连接；embeddings 负责 BGE 推理；security 负责密码、会话和权限。"
    "这样可以把“数据库能力”和“页面展示”分开，也便于测试时直接调用 service。"
)
figure(FIG / "architecture.png", "系统架构与数据流", width_cm=13.8)
table(
    ["模块", "文件", "主要职责"],
    [
        ["认证与权限", "security.py, routes.py", "登录、退出、PBKDF2、CSRF、角色装饰器"],
        ["商品", "services/products.py", "CRUD、校验、上下架、向量重建、相似商品"],
        ["供应商", "services/suppliers.py", "档案、状态、草稿采购单检查"],
        ["采购入库", "services/inventory.py", "创建采购单、确认入库、锁、流水"],
        ["销售出库", "services/inventory.py", "行锁、库存校验、扣减、流水"],
        ["库存流水", "services/inventory.py", "分页、筛选、before/after 追溯"],
        ["语义检索", "services/search.py, embeddings.py", "BGE 编码、向量 SQL、相似度、日志"],
        ["报表", "services/reports.py", "仪表盘、分类/供应商/月度/ Top 8"],
        ["审计", "services/audit.py", "登录、商品、入库、出库留痕"],
    ],
    [3.0, 5.0, 7.0],
    "功能模块",
)
h2("7.2 界面设计")
body(
    "界面采用深色侧边栏 + 浅色内容区的布局，左侧按“工作台、库存业务、分析与系统”分组；"
    "顶部显示当前页面、智能找货入口和用户角色。所有页面均为响应式，窄屏时侧边栏收起为抽屉。"
    "下面给出登录、运营概览、商品管理、商品详情、智能找货、采购单详情和统计报表的实际运行截图。"
)
figure(SHOT / "login.png", "登录页：角色演示账号与系统能力概览", width_cm=13.3)
body(
    "登录页左侧展示系统定位和三条能力线（业务 SQL、事务一致性、语义检索），右侧是登录表单和三个演示账号。"
    "点击“填入”可以快速填充账号，便于课堂演示；密码框支持显示/隐藏。"
)
figure(SHOT / "dashboard_report.png", "管理员运营概览：KPI、出入库趋势、库存健康度、预警和最近流水", width_cm=15.2)
body(
    "运营概览把关键数字放在首屏：在售商品 40 款、库存 812 件、库存成本 24,720.00 元、8 款预警。"
    "右侧环形图按“健康/低库存/缺货”展示库存结构；下方是低库存清单、最近流水、分类库存和最近语义检索。"
    "所有数字来自 SQL 聚合，不是前端写死。"
)
figure(SHOT / "products_report.png", "商品管理：筛选、库存进度、状态徽标和权限化操作", width_cm=15.2)
body(
    "商品列表支持按关键词、分类、供应商、库存状态、上下架状态、价格区间和排序筛选。"
    "库存列同时显示数量、安全库存进度条和状态；查询用户看不到“成本”列和供应商筛选。"
    "操作列按角色显示“详情/编辑”，编辑仅管理员可见。"
)
figure(SHOT / "product_detail.png", "商品详情：实时价格/库存、语义相似商品和库存流水", width_cm=15.2)
body(
    "商品详情把“主数据、库存状态、语义相似商品、库存流水”放在同一页。相似商品由商品向量的 L2 距离计算，"
    "而不是同分类硬编码；库存流水展示 before/after、单号和操作人，便于追溯。"
)
figure(SHOT / "search_report.png", "智能找货：自然语言查询、结构化过滤、相似度和实时库存", width_cm=15.2)
body(
    "智能找货页的查询框接受自然语言，下方可叠加分类、价格、只看有货等结构化条件。"
    "结果卡片展示排名、语义相似度、L2 距离、价格、库存状态、分类和供应商；"
    "页面明确提示“相似度只用于排序参考，不是概率”。"
)
figure(SHOT / "inbound_detail_report.png", "采购单详情：明细、金额、入库操作和事务结果", width_cm=15.2)
body(
    "采购单详情展示供应商、联系人、明细、金额合计和状态。草稿状态可以“确认入库”或“取消”；"
    "确认入库后状态变为“已入库”，页面出现入库流水和“事务已提交”提示。"
)
figure(SHOT / "reports_report.png", "统计报表：月度出入库、分类库存、供应商汇总、出库 Top 8 和检索质量", width_cm=15.2)
body(
    "统计报表页把多表 JOIN、聚合、Top-N 和检索日志统计集中展示，并在每张卡片下提供可展开的 SQL，"
    "方便答辩时解释“数字是怎么算出来的”。"
)
h2("7.3 事务设计")
body(
    "入库和出库是系统最关键的两个事务。两者都遵循“先锁后校验、再写、最后提交”的顺序；"
    "失败时统一 rollback。图 11 给出两个事务的控制流。"
)
figure(FIG / "transactions.png", "采购入库与销售出库事务控制流", width_cm=15.8)
body(
    "以出库为例，核心代码如下（省略参数校验和审计细节）。SELECT ... FOR UPDATE 会锁住商品行，"
    "第二个并发事务必须等待第一个提交后才能读到新库存，因此不会出现两个事务都看到 5 件、都扣 4 件的超卖。"
)
code(
    "with db.transaction() as conn:\n"
    "    with conn.cursor() as cur:\n"
    "        cur.execute(\n"
    "            \"SELECT id, sku, name, stock, status, price, unit \"\n"
    "            \"FROM products WHERE id = %s FOR UPDATE\", (product_id,))\n"
    "        product = cur.fetchone()\n"
    "        if not product or product['status'] != 'on_sale':\n"
    "            raise Conflict('商品不存在或已下架')\n"
    "        before = int(product['stock'])\n"
    "        if quantity > before:\n"
    "            raise Conflict(f'库存不足：当前仅有 {before} {product[\"unit\"]}')\n"
    "        after = before - quantity\n"
    "        cur.execute('UPDATE products SET stock = %s WHERE id = %s', (after, product_id))\n"
    "        cur.execute(\n"
    "            'INSERT INTO stock_movements (product_id, movement_type, quantity, '\n"
    "            'before_stock, after_stock, unit_price, ref_type, order_no, operator_id, remark) '\n"
    "            'VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)',\n"
    "            (product_id, 'out', quantity, before, after, product['price'],\n"
    "             'sale', order_no, user['id'], remark))\n"
    "        audit.write(conn, user, 'OUTBOUND', 'product', product_id, detail, ip)\n",
    title="销售出库事务（services/inventory.py 节选）",
)
body(
    "确认入库除了锁定采购单，还要锁定所有商品行。为避免死锁，系统先按 product_id 排序，再逐个 SELECT ... FOR UPDATE；"
    "这与出库只锁一个商品行的顺序一致。采购单状态从 draft 改为 received 后，重复点击“确认入库”会在状态校验处被拒绝，"
    "不会重复加库存。"
)
h3("7.3.1 事务一致性验证")
body(
    "测试 test_10 创建一张含 1 行明细的采购单，确认入库后断言：商品库存从 0 变为 10；只新增 1 条入库流水；"
    "流水 before=0、after=10；再次入库抛出冲突且库存仍为 10；出库 3 件后库存 7，并新增 1 条出库流水；"
    "出库 9999 件被拒绝，库存仍为 7，流水条数不变。测试 test_13 用两个线程同时出库 4 件（初始 5 件），"
    "结果严格为一个成功、一个库存不足，最终库存 1、出库流水 1 条。"
)
h2("7.4 智能检索设计")
body(
    "智能检索的目标不是“做一个聊天窗口”，而是让向量能力服务于商品业务数据。设计分为写入、查询、展示和权限四个环节。"
)
h3("7.4.1 向量写入与更新")
body(
    "商品新增或修改时，service 先做业务校验，再用 BGE 对“商品名 + 简介”编码，得到 512 维归一化向量，"
    "最后在同一个事务中更新商品行和 embedding，并写审计日志。这样不会出现“商品已改、向量还是旧的”的半更新状态。"
    "下架或删除时保留 embedding，但把 status 改为 off_sale；检索 SQL 固定 status='on_sale'，"
    "因此该商品立即从检索结果中消失，历史数据仍可审计。"
)
code(
    "text = f\"{payload['name']}。{payload['description']}\"\n"
    "vector = get_embedder().encode_one(text)          # 512 维，L2 已归一化\n"
    "literal = vector_literal(vector)                  # '[0.013, -0.028, ...]'\n"
    "with db.transaction() as conn:\n"
    "    with conn.cursor() as cur:\n"
    "        cur.execute(\n"
    "            'UPDATE products SET name=%s, description=%s, embedding=%s WHERE id=%s',\n"
    "            (name, description, literal, product_id))\n"
    "        audit.write(conn, user, 'PRODUCT_UPDATE', 'product', product_id,\n"
    "                    '更新商品并重建语义向量', ip)\n",
    title="商品更新与向量重建（services/products.py 节选）",
)
h3("7.4.2 向量查询")
body(
    "查询时先给用户输入加 BGE 中文检索指令“为这个句子生成表示以用于检索相关文章：”，再编码为查询向量；"
    "商品侧不加指令。SQL 在 products、categories、suppliers 三表 JOIN 的基础上计算 l2_distance，"
    "并把价格、库存、分类、供应商一起返回，因此结果不是孤立的向量 id 列表。"
)
code(
    "SELECT p.id, p.sku, p.name, p.price, p.stock, p.unit,\n"
    "       c.name AS category_name, s.name AS supplier_name,\n"
    "       l2_distance(p.embedding, %s) AS distance\n"
    "FROM products p\n"
    "JOIN categories c ON c.id = p.category_id\n"
    "JOIN suppliers s ON s.id = p.supplier_id\n"
    "WHERE p.status = 'on_sale' AND p.embedding IS NOT NULL\n"
    "  AND (%s IS NULL OR p.category_id = %s)\n"
    "  AND (%s IS NULL OR p.price <= %s)\n"
    "  AND (%s = 0 OR p.stock > 0)\n"
    "ORDER BY distance APPROXIMATE\n"
    "LIMIT %s;",
    title="语义检索 SQL（示意；应用按实际过滤条件拼接占位符）",
)
body(
    "应用实现中，无结构化过滤时使用 APPROXIMATE；有分类/价格/库存过滤时使用精确 ORDER BY distance，"
    "避免近似候选集丢条件。若 HNSW 索引仍在预热，查询返回空或 1210 错误，会自动重试精确检索，"
    "并在页面显示“HNSW 预热中，已自动切换精确向量检索”。"
)
h3("7.4.3 相似度与结果解释")
body(
    "BGE 输出向量和查询向量都做了 L2 归一化，因此 L2 距离 d 与余弦相似度 cos 满足 cos = 1 - d²/2。"
    "页面显示的“语义相似度”就是 cos × 100%，只用于排序参考，不设固定阈值判断是否相关。"
    "结果标签按排名给出“最相关 / 高度相关 / 相关 / 探索”，避免把 0.65 的余弦误读为“65% 概率相关”。"
    "页面同时显示 L2 距离，便于答辩时解释排序依据。"
)
h3("7.4.4 权限与可见性")
body(
    "当前题目的商品是公开数据，检索只返回在售商品；viewer 不返回成本价和供应商联系方式。"
    "权限过滤发生在 SQL 的 WHERE 和 SELECT 中，而不是先取出全部数据再用提示词隐藏。"
    "如果未来扩展私有商品，只需在检索 SQL 中加入“商品所有者/可见范围”条件，"
    "这与题目二 RAG 的“先权限过滤再检索”原则一致。"
)
h2("7.5 异常处理设计")
table(
    ["异常场景", "触发点", "处理方式", "数据库状态"],
    [
        ["库存不足", "出库校验", "409 + 当前库存提示", "库存与流水不变"],
        ["重复入库", "采购单状态检查", "409 + 已入库提示", "库存不变"],
        ["重复 SKU/供应商编码", "唯一索引 1062", "400 + 字段错误", "事务回滚"],
        ["非法数量/价格", "service 校验", "400 + 字段错误", "不执行 SQL"],
        ["商品已下架", "出库/入库校验", "409", "库存不变"],
        ["有库存仍下架", "soft_delete", "409 + 先出库提示", "状态不变"],
        ["无权限", "路由装饰器/service", "403 + 错误页", "无写入"],
        ["CSRF 缺失", "before_request", "400 + 刷新提示", "无写入"],
        ["数据不存在", "查询/更新", "404 + 错误页", "无写入"],
        ["Embedding 模型缺失", "商品保存/检索", "503 + 模型路径提示", "商品不落库/检索失败"],
        ["数据库异常", "全局异常处理", "500 + 回滚 + 日志", "事务回滚"],
    ],
    [3.6, 4.0, 5.0, 4.0],
    "异常处理矩阵",
)

h2("7.6 小结")
body(
    "本章给出了系统的分层模块、主要页面、两个关键事务、智能检索链路和异常处理矩阵。"
    "实现上坚持“业务数据是主体、向量是增强”：商品与向量在同一事务中更新，检索 SQL 始终带在售状态，"
    "事务和权限都在服务端与数据库层落实，而不是停留在页面提示。下一章用真实测试验证这些设计。"
)

# ---------------------------------------------------------------------------
# 8. Testing
# ---------------------------------------------------------------------------
h1("八、测试和运行")
h2("8.1 测试环境与方法")
body(
    "测试使用独立的临时 SeekDB 数据目录，不破坏演示库。测试开始前调用 init_db.initialize() 建库、写入 40 款商品和 115 条流水，"
    "并用 BGE 生成 40 条向量；然后创建 Flask test client，通过真实 HTTP 路由和真实 service 访问数据库。"
    "测试覆盖正常流程、非法输入、权限、CSRF、事务回滚、并发和语义检索。"
)
table(
    ["项目", "内容"],
    [
        ["测试框架", "Python unittest；Flask test client；真实 SeekDB；真实 BGE ONNX"],
        ["测试数据", "临时目录；40 商品、6 分类、7 供应商、3 用户、3 采购单、115 流水"],
        ["执行命令", "python -m unittest discover -s tests -v"],
        ["测试数量", "14 个测试方法（含多个子断言）"],
        ["执行结果", "Ran 14 tests in 6.715s；OK"],
        ["测试输出", "docs/test_output.txt"],
    ],
    [4.0, 12.0],
    "测试环境",
)
h2("8.2 功能测试用例")
table(
    ["编号", "测试场景", "输入/操作", "预期结果", "实际"],
    [
        ["TC-01", "管理员登录", "admin/Admin@123", "302 到 /，显示运营概览", "通过"],
        ["TC-02", "错误密码", "admin/wrong", "401，提示用户名或密码不正确", "通过"],
        ["TC-03", "创建商品", "TEST-901，填写名称/分类/价格/简介", "详情页；embedding 非空；检索 Top-3 命中", "通过"],
        ["TC-04", "修改商品", "名称/简介改为桌面收纳盒", "向量重建；新查询命中，旧查询不再 Top-1", "通过"],
        ["TC-05", "重复 SKU", "使用 DORM-001 创建", "400，SKU 已存在", "通过"],
        ["TC-06", "采购入库", "TEST-902，数量 10", "库存 10；1 条入库流水；before=0/after=10", "通过"],
        ["TC-07", "重复入库", "对同一采购单再次确认", "409；库存仍 10；流水仍 1 条", "通过"],
        ["TC-08", "销售出库", "TEST-902 出库 3", "库存 7；新增出库流水；before=10/after=7", "通过"],
        ["TC-09", "库存不足", "出库 9999", "409；库存仍 7；流水条数不变", "通过"],
        ["TC-10", "有库存下架", "DORM-001 下架", "409；状态不变", "通过"],
        ["TC-11", "viewer 越权", "GET /products/new、/inbound、/reports", "403", "通过"],
        ["TC-12", "viewer 成本隔离", "GET /products/1", "页面不出现成本价 ¥48.00", "通过"],
        ["TC-13", "CSRF 缺失", "POST /products/new 不带 token", "400", "通过"],
        ["TC-14", "下架商品检索", "STUDY-007 改为 off_sale 后检索", "结果中不包含该商品", "通过"],
        ["TC-15", "语义查询", "5 组自然语言查询", "期望 SKU 均进入 Top-5", "通过"],
        ["TC-16", "视图/聚合", "查询 v_category_stats、v_low_stock、v_monthly_flow", "返回 6 个分类、8 个预警、4 个月份", "通过"],
    ],
    [2.0, 2.5, 4.5, 4.5, 2.1],
    "功能与权限测试用例",
    font_size=8.0,
    keep_together=False,
)
h2("8.3 权限与异常测试")
body(
    "权限测试使用三个独立 test client 分别登录 admin、operator、viewer。viewer 访问 /products/new、/inbound、/reports、/audit 均返回 403；"
    "operator 访问 /products/new 返回 403，但 /inbound 返回 200；admin 访问 /audit 返回 200。"
    "成本隔离用页面全文断言：viewer 的商品详情不包含 ¥48.00（DORM-001 的成本价），而 admin 的商品列表包含成本列。"
)
body(
    "异常测试覆盖：错误密码 401、CSRF 缺失 400、重复 SKU 400、库存不足 409、重复入库 409、有库存下架 409、"
    "非法出库数量 400、采购单重复行 400。所有失败场景都断言数据库状态未发生部分变化。"
)
h2("8.4 事务与并发测试")
code(
    "test_10_inbound_and_outbound_are_atomic ... ok\n"
    "test_11_invalid_outbound_quantity ... ok\n"
    "test_12_po_create_with_duplicate_lines_rejected ... ok\n"
    "test_13_concurrent_outbound_does_not_oversell ... ok\n"
    "----------------------------------------------------------------------\n"
    "Ran 14 tests in 6.715s\n"
    "OK",
    title="测试输出摘录（docs/test_output.txt）",
)
body(
    "并发测试的设计是：先通过采购入库把测试商品库存置为 5；两个线程用 threading.Barrier 同时开始，"
    "各自请求出库 4；service 使用 SELECT ... FOR UPDATE 锁商品行。第一个事务读到 5、扣到 1 并提交；"
    "第二个事务等待锁释放后读到 1，因 4 > 1 抛出库存不足。最终 outcomes 为 ['conflict', 'ok']，"
    "库存为 1，出库流水恰好 1 条。这个测试证明了行锁和事务边界确实生效，而不是只在前端做库存校验。"
)
h2("8.5 语义检索效果测试")
table(
    ["查询", "Top-1 商品", "相似度", "Top-5 命中", "热查询"],
    [
        ["适合宿舍使用的便携小台灯", "DORM-001 轻量折叠护眼台灯", "65.1%", "是", "—"],
        ["给手机和电脑一起快充的充电头", "DIGI-001 65W 氮化镓充电器", "67.1%", "是", "35.7 ms"],
        ["久坐腰疼，想买个靠垫", "CARE-002 人体工学腰靠", "67.8%", "是", "37.3 ms"],
        ["清理床单和外套上的头发", "CLEAN-001 可撕粘毛滚筒", "51.7%", "是", "57.5 ms"],
        ["冬天在宿舍随时喝热水", "KITCH-005 恒温马克杯", "55.4%", "是", "55.0 ms"],
    ],
    [4.6, 4.6, 2.1, 2.2, 2.1],
    "语义检索效果（docs/lab3_output.txt）",
    font_size=8.2,
)
body(
    "5 组查询的 Top-1 全部正确。值得注意的是，“清理床单和外套上的头发”的绝对相似度只有 51.7%，"
    "但这不代表检索失败：BGE 的余弦值不是校准概率，短 query 与长 passage 的绝对值本来就会偏低；"
    "系统用排名标签而不是固定阈值来展示相关性。另一个值得说明的案例是“适合宿舍使用的便携小台灯”，"
    "Top-2/Top-3 是显示器挂灯和磁吸酷毙灯，它们同属照明场景，属于合理的语义近邻；"
    "而真正的台灯 DORM-001 排在 Top-1。"
)
body(
    "检索的局限也在测试中暴露：查询“清理床单上的头发”时，Top-2 是平板拖把，Top-3 甚至出现数据线，"
    "说明 512 维小模型对细粒度的“粘毛/吸尘/拖把”区分仍有噪声；同时，人工构造的 40 条商品规模太小，"
    "不能据此得出工业级召回率结论。这些将在总结中作为不足说明。"
)
h2("8.6 运行与复现")
body(
    "复现步骤：① 安装 Python 3.12，进入项目目录创建虚拟环境；② pip install -r requirements.txt；"
    "③ python init_db.py 初始化数据库和向量；④ python run.py 启动；⑤ 浏览器访问 http://127.0.0.1:5000，"
    "使用 admin/Admin@123、operator/Oper@123、viewer/View@123 登录；⑥ 运行 python -m unittest discover -s tests -v 复跑测试。"
)
code(
    "python -m venv .venv\n"
    ".venv\\Scripts\\activate\n"
    "pip install -r requirements.txt\n"
    "python init_db.py\n"
    "python run.py",
    title="Windows 启动命令",
)
body(
    "演示数据可通过 python init_db.py 随时重置；该命令会删除并重建 smart_inventory 数据库，"
    "重新写入 40 款商品、115 条库存流水和 40 条 BGE 向量。嵌入式 SeekDB 同一数据目录同时只允许一个进程打开，"
    "因此重置前必须先停止 Flask 服务。"
)

# ---------------------------------------------------------------------------
# 9. Summary
# ---------------------------------------------------------------------------
h1("九、总结")
h2("9.1 系统特色")
bullet("**业务与智能同库**：商品、库存、流水和 embedding 在同一个 SeekDB 数据库中，检索结果通过 JOIN 回到实时业务数据，不存在跨库同步。")
bullet("**事务可验证**：入库和出库都使用行锁 + 事务；并发测试用两个线程证明不会超卖，测试结果可复现。")
bullet("**权限多层落实**：前端隐藏、路由装饰器、service 复核、数据库约束四层，viewer 的成本价不会出现在 SQL 结果和页面中。")
bullet("**检索可解释**：页面同时展示 Top-K、L2 距离、余弦换算和排名标签，明确相似度不是概率；报告记录失败案例和局限。")
bullet("**工程可复现**：init_db.py 一键初始化，14 个测试全部通过，README、SQL、截图、演示账号齐全。")
h2("9.2 不足与改进")
bullet("**数据规模小**：40 款商品、115 条流水只能验证功能正确性，不能代表万级 SKU 的 ANN 召回率和性能；后续应生成更大规模数据并测 Recall@K、P99。")
bullet("**语义模型较小**：bge-small-zh 512 维在细粒度品类（粘毛/吸尘/拖把）上仍有噪声；可尝试更大模型、领域微调或 hybrid（BM25 + 向量）检索。")
bullet("**业务范围有限**：未实现退货、换货、多仓库调拨、批次/保质期、采购审批流；这些是下一步扩展方向。")
bullet("**权限模型较简单**：当前是角色级 RBAC，未实现行级数据权限；若扩展到多门店/多租户，需要在 SQL 中加入门店/租户条件。")
bullet("**生成式能力未接入**：当前是语义召回，不是 RAG 问答；未来可在检索结果上增加带引用的 LLM 回答，但必须保持“先权限过滤、再检索、再生成”。")
h2("9.3 心得体会")
body(
    "这次实验最大的收获不是“把页面做出来”，而是理解了数据库应用系统中“约束、事务、权限”三件事必须落到服务端和数据库层。"
    "一开始我们只在前端校验库存，测试并发时立刻出现了两个请求都认为库存足够的现象；加入 SELECT ... FOR UPDATE 后，"
    "第二个事务被迫等待，才真正理解行锁和事务边界。另一个教训是向量检索不是魔法：BGE 会把“宿舍、床头、阅读”这些场景联系起来，"
    "但也会把“拖把”和“粘毛滚筒”排得很近；只有把结构化过滤、权限、实时库存和可解释的相似度一起做好，"
    "智能功能才是业务系统的一部分，而不是一个独立的演示窗口。"
)

h2("9.4 致谢")
body(
    "感谢任课教师赵鸿尧老师在课程讲授、选题和实验报告规范上的指导，感谢助教在 SeekDB 环境和验收安排上的帮助。"
    "感谢小组成员在需求分析、数据库设计、后端实现、语义检索和测试中的分工协作。"
    "本报告中的商品、供应商、价格和流水均为课程演示虚构数据，不涉及真实企业或个人信息。"
)

# ---------------------------------------------------------------------------
# References / appendix
# ---------------------------------------------------------------------------
h1("附. 参考文献")
refs = [
    "[1] 王珊, 萨师煊. 数据库系统概论（第6版）[M]. 北京: 高等教育出版社, 2023.",
    "[2] Elmasri R, Navathe S B. Fundamentals of Database Systems (7th Edition)[M]. Pearson, 2016.",
    "[3] OceanBase. seekdb: AI-native search database[EB/OL]. https://github.com/oceanbase/seekdb.",
    "[4] OceanBase. SeekDB 文档[EB/OL]. https://www.seekdb.ai/zh-CN.",
    "[5] OceanBase. pyseekdb: Python SDK for SeekDB[EB/OL]. https://github.com/oceanbase/pyseekdb.",
    "[6] BAAI. BGE-small-zh-v1.5 model card[EB/OL]. https://huggingface.co/BAAI/bge-small-zh-v1.5.",
    "[7] Pallets Projects. Flask Documentation[EB/OL]. https://flask.palletsprojects.com/.",
    "[8] PyMySQL. PyMySQL Documentation[EB/OL]. https://pymysql.readthedocs.io/.",
    "[9] Microsoft. ONNX Runtime Documentation[EB/OL]. https://onnxruntime.ai/docs/.",
    "[10] MySQL. MySQL 8.0 Reference Manual[EB/OL]. https://dev.mysql.com/doc/refman/8.0/en/.",
]
for ref in refs:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = None
    p.paragraph_format.left_indent = Cm(0.6)
    p.paragraph_format.first_line_indent = Cm(-0.6)
    p.paragraph_format.line_spacing = 1.4
    run = p.add_run(ref)
    set_run_font(run, BODY_FONT, 10.5, color=INK)

h1("附录 A  核心 SQL")
body("A.1 商品表（含向量索引）建表语句：")
code(
    "CREATE TABLE products (\n"
    "    id           INT           NOT NULL AUTO_INCREMENT,\n"
    "    sku          VARCHAR(32)   NOT NULL,\n"
    "    name         VARCHAR(120)  NOT NULL,\n"
    "    category_id  INT           NOT NULL,\n"
    "    supplier_id  INT           NOT NULL,\n"
    "    price        DECIMAL(10,2) NOT NULL,\n"
    "    cost_price   DECIMAL(10,2) NOT NULL DEFAULT 0.00,\n"
    "    stock        INT           NOT NULL DEFAULT 0,\n"
    "    safety_stock INT           NOT NULL DEFAULT 0,\n"
    "    unit         VARCHAR(16)   NOT NULL DEFAULT '件',\n"
    "    description  TEXT          NULL,\n"
    "    image_url    VARCHAR(255)  NULL,\n"
    "    status       VARCHAR(16)   NOT NULL DEFAULT 'on_sale',\n"
    "    embedding    VECTOR(512)   NULL,\n"
    "    created_at   DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,\n"
    "    updated_at   DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,\n"
    "    PRIMARY KEY (id),\n"
    "    UNIQUE KEY uk_products_sku (sku),\n"
    "    KEY idx_products_category (category_id),\n"
    "    KEY idx_products_supplier (supplier_id),\n"
    "    KEY idx_products_status_stock (status, stock),\n"
    "    CONSTRAINT fk_products_category FOREIGN KEY (category_id) REFERENCES categories (id),\n"
    "    CONSTRAINT fk_products_supplier FOREIGN KEY (supplier_id) REFERENCES suppliers (id),\n"
    "    CONSTRAINT chk_products_stock CHECK (stock >= 0),\n"
    "    VECTOR INDEX idx_products_vec (embedding) WITH (DISTANCE = L2, TYPE = hnsw, LIB = vsag)\n"
    ") ORGANIZATION = HEAP DEFAULT CHARSET = utf8mb4;",
    size=7.6,
)
body("A.2 多表 JOIN + 低库存筛选：")
code(
    "SELECT p.sku, p.name, c.name AS category_name, s.name AS supplier_name,\n"
    "       p.price, p.stock, p.safety_stock,\n"
    "       CASE WHEN p.stock = 0 THEN 'out'\n"
    "            WHEN p.stock <= p.safety_stock THEN 'low'\n"
    "            ELSE 'normal' END AS stock_status\n"
    "FROM products p\n"
    "JOIN categories c ON c.id = p.category_id\n"
    "JOIN suppliers s ON s.id = p.supplier_id\n"
    "WHERE p.status = 'on_sale'\n"
    "ORDER BY p.stock ASC, p.price ASC;",
    size=7.8,
)
body("A.3 分类聚合统计：")
code(
    "SELECT c.name AS category_name, COUNT(p.id) AS product_count,\n"
    "       COALESCE(SUM(p.stock), 0) AS stock_qty,\n"
    "       ROUND(COALESCE(SUM(p.cost_price * p.stock), 0), 2) AS cost_value,\n"
    "       SUM(CASE WHEN p.stock <= p.safety_stock THEN 1 ELSE 0 END) AS warning_count\n"
    "FROM categories c\n"
    "LEFT JOIN products p ON p.category_id = c.id AND p.status = 'on_sale'\n"
    "GROUP BY c.id, c.name\n"
    "ORDER BY stock_qty DESC;",
    size=7.8,
)
body("A.4 语义检索（向量字面量由参数绑定，示例省略 512 个分量）：")
code(
    "SELECT p.id, p.sku, p.name, p.price, p.stock, p.unit,\n"
    "       c.name AS category_name,\n"
    "       l2_distance(p.embedding, %s) AS distance\n"
    "FROM products p\n"
    "JOIN categories c ON c.id = p.category_id\n"
    "JOIN suppliers s ON s.id = p.supplier_id\n"
    "WHERE p.status = 'on_sale' AND p.embedding IS NOT NULL\n"
    "ORDER BY distance APPROXIMATE\n"
    "LIMIT %s;",
    size=7.8,
)

h1("附录 B  演示账号、分工与提交清单")
table(
    ["用户名", "密码", "角色", "演示重点"],
    [
        ["admin", "Admin@123", "管理员", "商品维护、供应商、入库、出库、报表、审计"],
        ["operator", "Oper@123", "仓库操作员", "采购单、确认入库、销售出库、流水"],
        ["viewer", "View@123", "查询用户", "商品目录、语义找货、成本价隔离"],
    ],
    [3.0, 3.0, 3.0, 7.0],
    "演示账号",
)
body("小组分工（提交前请把“成员A/B/C”替换为实际姓名、学号）：")
table(
    ["成员", "主要工作", "占比"],
    [
        ["成员A（姓名/学号待填）", "需求分析、ER 图、关系模式、数据字典、报告统稿", "35%"],
        ["成员B（姓名/学号待填）", "Flask 后端、权限/CSRF、商品/供应商/报表、前端页面", "35%"],
        ["成员C（姓名/学号待填）", "SeekDB 向量检索、BGE、测试、截图、演示视频", "30%"],
    ],
    [5.0, 9.0, 2.0],
    "小组分工",
)
body("提交清单：")
for item in (
    "源代码与运行说明：README.md、requirements.txt、run.py、init_db.py",
    "数据库设计文档：本报告第五章、第六章；E-R 图 report/figures/er_conceptual.png；物理表间关联图 report/figures/er_diagram.png",
    "SQL 文件：sql/schema.sql、sql/seed.sql、sql/queries.sql",
    "系统功能说明：本报告第七章；演示账号见附录 B",
    "测试材料：tests/test_system.py、docs/test_output.txt、本报告第八章",
    "演示材料：docs/screenshots/ 下的登录、概览、商品、检索、采购、报表、403 截图",
    "实验 0/3 材料：labs/lab0_basics.py、labs/experiment3/（完整 00–09）、labs/lab3_semantic_demo.py、docs/lab0_output.txt、docs/experiment3_output.txt、docs/experiment3_summary.md、docs/lab3_output.txt",
):
    bullet(item, size=11)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(18)
run = p.add_run("— 报告完 —")
set_run_font(run, BODY_FONT, 10.5, color=MUTED)

# Save ---------------------------------------------------------------------
OUT_DOCX.parent.mkdir(parents=True, exist_ok=True)
doc.save(OUT_DOCX)
print(f"Wrote {OUT_DOCX}")
print(f"Figures: {figure_no}; tables: {table_no}")
