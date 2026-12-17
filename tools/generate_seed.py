"""Generate deterministic demo data for 智汇仓.

This script is a development helper: it prints/creates ``sql/seed.sql`` and the
small SVG product illustrations used by the web UI.  Runtime seeding is done by
``init_db.py`` from the generated SQL file.
"""
from __future__ import annotations

import hashlib
import html
import random
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
SQL_DIR = BASE_DIR / "sql"
PRODUCT_IMAGE_DIR = BASE_DIR / "app" / "static" / "products"

CATEGORIES = [
    (1, "宿舍生活", "🛏️", 10, "#e8f1ff", "#2563eb"),
    (2, "数码配件", "🔌", 20, "#ecfdf5", "#059669"),
    (3, "办公学习", "📚", 30, "#fff7ed", "#ea580c"),
    (4, "厨房小电", "🍳", 40, "#fef2f2", "#dc2626"),
    (5, "清洁收纳", "🧹", 50, "#f5f3ff", "#7c3aed"),
    (6, "健康护理", "🌿", 60, "#f0fdfa", "#0d9488"),
]

SUPPLIERS = [
    (1, "SUP-01", "青禾家居（杭州）有限公司", "林晓", "0571-8899-1201", "linxiao@qinghe.example", "浙江省杭州市余杭区文一西路 88 号", "active"),
    (2, "SUP-02", "极客数码（深圳）有限公司", "陈拓", "0755-2666-8802", "chentuo@geek.example", "广东省深圳市南山区科技园科苑路 15 号", "active"),
    (3, "SUP-03", "简居日用品（宁波）有限公司", "周宁", "0574-8722-3303", "zhouning@jianju.example", "浙江省宁波市鄞州区四明中路 66 号", "active"),
    (4, "SUP-04", "小焙电器（广州）有限公司", "梁悦", "020-3888-4404", "liangyue@xiaobei.example", "广东省广州市天河区体育西路 101 号", "active"),
    (5, "SUP-05", "净界清洁（苏州）有限公司", "沈洁", "0512-6677-5505", "shenjie@jingjie.example", "江苏省苏州市工业园区星湖街 218 号", "active"),
    (6, "SUP-06", "舒研健康（成都）有限公司", "唐舒", "028-8555-6606", "tangshu@shuyan.example", "四川省成都市武侯区天府三街 199 号", "active"),
    (7, "SUP-07", "旧供应商（演示停用）", "王停", "000-0000-0000", "inactive@example.com", "—", "inactive"),
]

# sku, name, category_id, supplier_id, price, cost, stock, safety, unit, emoji, description
PRODUCTS = [
    ("DORM-001", "轻量折叠护眼台灯", 1, 1, 89.00, 48.00, 18, 6, "盏", "💡",
     "三档色温，无频闪，USB-C 充电，折叠后只有手掌大小。适合宿舍书桌、床头阅读，也可以在停电时当应急灯使用。"),
    ("DORM-002", "磁吸酷毙灯", 1, 1, 49.00, 25.00, 6, 8, "盏", "🔦",
     "免打孔磁吸安装，可以贴在床架、书桌下方或衣柜里。暖光夜读不刺眼，光线集中，不容易打扰已经休息的室友。"),
    ("DORM-003", "静音桌面小风扇", 1, 1, 59.00, 30.00, 0, 5, "台", "🌀",
     "三档柔风，低噪电机，可夹可立。夏天在宿舍午休、图书馆学习或办公室加班时送来清凉，不吵人。"),
    ("DORM-004", "迷你加湿器", 1, 1, 69.00, 35.00, 12, 5, "台", "💧",
     "USB 供电，细腻雾化，带夜间氛围灯。缓解空调房和暖气房的干燥，放在床头或办公桌都很合适。"),
    ("DORM-005", "宿舍床边挂篮", 1, 1, 29.00, 12.00, 35, 8, "个", "🧺",
     "免安装挂在床沿，放手机、眼镜、纸巾、水杯和充电线，拿取方便，不占用本来就紧张的书桌空间。"),
    ("DORM-006", "可折叠床上书桌", 1, 1, 79.00, 42.00, 9, 5, "张", "🛏️",
     "折叠收纳，加厚桌面，床上学习、追剧、吃早餐都稳当。桌腿可调节，适合空间有限的学生宿舍。"),
    ("DORM-007", "遮光床帘", 1, 1, 129.00, 70.00, 4, 6, "套", "🪟",
     "强遮光、透气防尘，免打孔安装，打造独立的睡眠空间。室友晚睡开灯时也能睡得安稳。"),
    ("DIGI-001", "65W 氮化镓充电器", 2, 2, 129.00, 75.00, 22, 10, "个", "🔌",
     "一个充电头同时给笔记本、平板和手机快充，体积小巧，出差旅行只带一个。支持多协议快充，插脚可折叠。"),
    ("DIGI-002", "磁吸无线充电宝", 2, 2, 159.00, 95.00, 7, 10, "个", "🔋",
     "10000mAh 容量，磁吸贴合手机，支持无线和有线双向快充。通勤、上课和短途旅行不用再带数据线。"),
    ("DIGI-003", "三合一无线充电支架", 2, 2, 199.00, 120.00, 14, 6, "个", "📱",
     "手机、耳机、手表同时充电，桌面告别多根数据线。支架角度可调，边充电边看视频很方便。"),
    ("DIGI-004", "编织快充数据线", 2, 2, 29.00, 9.00, 60, 20, "根", "🔗",
     "尼龙编织耐弯折，支持 100W 快充，1.5 米长度适合床头、书桌和沙发使用。接口加固，不易断裂。"),
    ("DIGI-005", "七合一扩展坞", 2, 2, 179.00, 105.00, 11, 6, "个", "🧩",
     "USB、HDMI、SD 卡和 PD 充电一口扩展。轻薄本接投影仪、移动硬盘和相机卡时必备，会议演示更从容。"),
    ("DIGI-006", "静音无线鼠标", 2, 2, 69.00, 32.00, 16, 8, "个", "🖱️",
     "按键静音，人体工学握感，2.4G 与蓝牙双模连接。图书馆、宿舍夜间使用不吵人，长时间办公也不累手。"),
    ("DIGI-007", "铝合金笔记本支架", 2, 2, 99.00, 55.00, 8, 5, "个", "💻",
     "六档高度调节，抬高屏幕保护颈椎，镂空设计帮助散热。折叠后可以放进电脑包，适合宿舍和工位。"),
    ("DIGI-008", "显示器挂灯", 2, 2, 149.00, 88.00, 8, 5, "盏", "🖥️",
     "挂在屏幕上方补光，不反光、不占桌面。夜间写代码、看论文时减轻眼睛疲劳，也能当宿舍阅读灯。"),
    ("STUDY-001", "康奈尔笔记本", 3, 3, 19.90, 8.00, 80, 20, "本", "📓",
     "分栏排版，封面耐磨，适合课堂笔记、错题整理和期末复习。内页纸张顺滑，钢笔书写不易洇墨。"),
    ("STUDY-002", "速干中性笔套装", 3, 3, 15.90, 6.00, 120, 30, "套", "🖊️",
     "0.5mm 黑色速干墨水，书写顺滑不脏手，考试和日常记录都适用。一套多支，宿舍和教室各放几支。"),
    ("STUDY-003", "桌面计时器", 3, 3, 39.00, 18.00, 5, 8, "个", "⏱️",
     "可视化倒计时，静音走时，番茄工作法和模拟考试计时都能用。旋转刻度，一眼看清剩余时间。"),
    ("STUDY-004", "可调节阅读书架", 3, 3, 69.00, 36.00, 13, 6, "个", "📖",
     "多角度调节，解放双手，放课本、平板和食谱都稳。适合长时间阅读、抄笔记和上网课。"),
    ("STUDY-005", "白板留言板", 3, 3, 59.00, 28.00, 9, 5, "块", "📝",
     "可擦写，附磁贴和笔，贴在宿舍门或书桌前记录待办、课程表和舍友留言。让每天的计划一眼可见。"),
    ("STUDY-006", "函数科学计算器", 3, 3, 89.00, 50.00, 10, 5, "个", "🧮",
     "支持统计、方程和矩阵运算，大学高数、线代和物理实验常用。按键清晰，考试携带方便。"),
    ("STUDY-007", "标签打印机", 3, 3, 219.00, 135.00, 3, 4, "台", "🏷️",
     "蓝牙连接手机，随手打印姓名贴、收纳标签和线缆标识。整理宿舍、实验室器材和文件时一目了然。"),
    ("KITCH-001", "便携电热水杯", 4, 4, 129.00, 78.00, 15, 6, "个", "☕",
     "300ml 小容量，插电即热，出差住酒店也能烧水泡茶。杯身轻便，放在行李箱里不占地方。"),
    ("KITCH-002", "双层保温饭盒", 4, 4, 79.00, 40.00, 24, 8, "个", "🍱",
     "分层装饭菜，内胆可微波加热，适合带饭上课或实习。密封盖防漏，放进书包也不怕洒。"),
    ("KITCH-003", "迷你电煮锅", 4, 4, 119.00, 68.00, 6, 8, "台", "🍲",
     "1.2L 容量，煮面、蒸蛋、涮火锅一锅搞定。适合小厨房和单身公寓，宿舍使用请先确认学校用电规定。"),
    ("KITCH-004", "便携榨汁杯", 4, 4, 99.00, 55.00, 18, 6, "个", "🥤",
     "无线便携，40 秒打果汁，Type-C 充电。健身后随时补充水果，清洗也方便。"),
    ("KITCH-005", "恒温马克杯", 4, 4, 139.00, 85.00, 9, 5, "个", "🥛",
     "55℃ 恒温，USB 供电，冬天在图书馆或办公室也能慢慢喝热水。杯盖带提示灯，温度状态一眼可见。"),
    ("KITCH-006", "316 不锈钢保温壶", 4, 4, 109.00, 60.00, 11, 5, "个", "🫖",
     "1L 大容量，24 小时保温，宿舍、教室和短途旅行都够用。宽口设计，方便清洗和放冰块。"),
    ("CLEAN-001", "可撕粘毛滚筒", 5, 5, 19.90, 7.00, 45, 12, "个", "🧹",
     "免水洗，撕纸即净，快速清理床单、外套和沙发上的头发与宠物毛。斜撕设计，使用起来很顺手。"),
    ("CLEAN-002", "无线手持吸尘器", 5, 5, 299.00, 180.00, 7, 5, "台", "🧼",
     "大吸力，配扁嘴和毛刷，清理键盘缝、床铺和宿舍角落的灰尘碎屑。无线设计，随手拿起就能用。"),
    ("CLEAN-003", "免手洗平板拖把", 5, 5, 89.00, 45.00, 13, 5, "把", "🪣",
     "一键刮水，干湿两用，窄缝也能伸进去。适合宿舍小面积地面清洁，不用弯腰手洗拖布。"),
    ("CLEAN-004", "分类垃圾桶", 5, 5, 49.00, 22.00, 21, 6, "个", "🗑️",
     "双仓分类，脚踏开盖，狭长身形放在书桌边不占地。干湿分离，倒垃圾时更方便。"),
    ("CLEAN-005", "多层鞋架", 5, 5, 69.00, 35.00, 8, 5, "个", "👟",
     "可叠放，承重稳，门口收纳运动鞋、拖鞋和雨伞。让宿舍地面保持整洁，找鞋也更快。"),
    ("CLEAN-006", "透明收纳箱", 5, 5, 39.00, 18.00, 30, 10, "个", "📦",
     "带盖防尘，可叠放，装换季衣物、零食和杂物。透明箱体找东西一目了然，不用全部倒出来。"),
    ("CLEAN-007", "真空压缩袋", 5, 5, 29.00, 10.00, 40, 12, "套", "🧳",
     "配手泵，压缩被褥和羽绒服，换季收纳节省一半衣柜空间。防潮防霉，适合宿舍和出租屋。"),
    ("CARE-001", "颈椎按摩仪", 6, 6, 199.00, 120.00, 6, 8, "台", "💆",
     "热敷加脉冲按摩，久坐低头后放松颈部。轻巧可随身携带，在宿舍、办公室和旅途中都能用。"),
    ("CARE-002", "人体工学腰靠", 6, 6, 89.00, 48.00, 12, 6, "个", "🪑",
     "记忆棉贴合腰部，办公椅和宿舍椅子上久坐更舒服。透气网面，夏天靠着也不闷热。"),
    ("CARE-003", "遮光睡眠眼罩", 6, 6, 29.00, 10.00, 50, 15, "个", "😴",
     "3D 立体遮光，柔软透气，午休和室友开灯时也能睡个好觉。可调节绑带，不压眼睛。"),
    ("CARE-004", "折叠泡脚桶", 6, 6, 99.00, 55.00, 10, 5, "个", "🦶",
     "可折叠收纳，保温盖设计，冬天睡前泡脚放松。宿舍空间小也能收进床底，不占地方。"),
    ("CARE-005", "防滑瑜伽垫", 6, 6, 79.00, 38.00, 17, 8, "张", "🧘",
     "加厚防滑，附收纳带，宿舍健身、拉伸和冥想都能用。卷起来靠墙放，不占太多空间。"),
]

# Inbound movements belonging to received purchase orders, applied after the
# base history.  Keys are 1-based product ids.
EXTRA_INBOUND = {
    1: (8, 2, "PO-20261112-3M8Q", "2026-11-13 09:35:00"),
    2: (4, 2, "PO-20261112-3M8Q", "2026-11-13 09:36:00"),
    8: (10, 1, "PO-20261105-7K2A", "2026-11-06 10:10:00"),
    9: (5, 1, "PO-20261105-7K2A", "2026-11-06 10:12:00"),
}

PURCHASE_ORDERS = [
    (1, "PO-20261105-7K2A", 2, "received", 2, "2026-11-05 15:20:00", "2026-11-06 10:15:00",
     "双十一前补充充电类热销库存"),
    (2, "PO-20261112-3M8Q", 1, "received", 2, "2026-11-12 11:00:00", "2026-11-13 09:40:00",
     "宿舍照明与床头用品补货"),
    (3, "PO-20261120-9T4B", 4, "draft", 2, "2026-11-20 16:10:00", None,
     "厨房小电冬季备货，待供应商确认交期"),
]
PURCHASE_ITEMS = [
    (1, 8, 10, 1), (1, 9, 5, 1),
    (2, 1, 8, 2), (2, 2, 4, 2),
    (3, 25, 6, 3), (3, 27, 4, 3),
]

SEARCH_LOG_ROWS = [
    (3, "适合宿舍使用的便携小台灯", 12, 1, 38, "2026-11-24 20:15:03"),
    (3, "给手机和电脑一起快充的充电头", 8, 8, 41, "2026-11-24 20:16:21"),
    (3, "久坐腰疼，想买个靠垫", 6, 37, 36, "2026-11-25 09:12:44"),
    (3, "清理床单上的头发", 9, 29, 33, "2026-11-25 10:02:11"),
    (3, "冬天在宿舍随时喝热水", 7, 27, 39, "2026-11-25 21:30:07"),
]

AUDIT_ROWS = [
    (1, "admin", "LOGIN", "user", 1, "管理员登录系统", "127.0.0.1", "2026-11-25 08:55:12"),
    (2, "operator", "PO_RECEIVE", "purchase_order", 2, "确认入库 PO-20261112-3M8Q，共 2 个商品", "127.0.0.1", "2026-11-13 09:40:00"),
    (2, "operator", "OUTBOUND", "product", 4, "销售出库 DORM-004 × 2，库存 14 → 12", "127.0.0.1", "2026-11-22 14:20:18"),
]


def _password_hash(password: str, username: str) -> str:
    salt = hashlib.sha256(("seed:" + username).encode("utf-8")).digest()[:16]
    iterations = 260_000
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"


def _q(value: object) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value).replace("\\", "\\\\").replace("'", "''")
    return f"'{text}'"


def _dt(text: str | None) -> str:
    return "NULL" if text is None else _q(text)


def _product_map() -> dict[int, dict]:
    result = {}
    for index, row in enumerate(PRODUCTS, start=1):
        sku, name, cat, sup, price, cost, stock, safety, unit, emoji, desc = row
        result[index] = {
            "id": index, "sku": sku, "name": name, "cat": cat, "sup": sup,
            "price": price, "cost": cost, "stock": stock, "safety": safety,
            "unit": unit, "emoji": emoji, "desc": desc,
        }
    return result


def build_movements(products: dict[int, dict]) -> list[dict]:
    moves: list[dict] = []
    seq = 0
    for pid, product in products.items():
        extra_qty, _po_id, _po_no, _extra_at = EXTRA_INBOUND.get(pid, (0, None, None, None))
        base_target = product["stock"] - extra_qty
        assert base_target >= 0, (pid, base_target)
        session_moves: list[dict] = []
        if base_target >= 8:
            c_qty = 2 + (pid % 4)
            c_qty = min(c_qty, base_target)
            b_qty = 1 + (pid % 5)
            a_qty = base_target + b_qty - c_qty
            if a_qty <= b_qty:
                c_qty = 0
                a_qty = base_target + b_qty
            open_month = 6 + (pid % 3)
            session_moves.append({"type": "in", "qty": a_qty, "at": f"2026-{open_month:02d}-{8 + (pid % 18):02d} 10:00:00",
                                  "ref_type": "opening", "order_no": f"OPEN-2026{open_month:02d}", "price": product["cost"],
                                  "operator": 1, "remark": "期初建账入库"})
            session_moves.append({"type": "out", "qty": b_qty, "at": f"2026-09-{5 + (pid % 23):02d} 14:30:00",
                                  "ref_type": "sale", "order_no": f"SO-202609-{pid:03d}", "price": product["price"],
                                  "operator": 2, "remark": "门店零售出库"})
            if c_qty:
                session_moves.append({"type": "in", "qty": c_qty, "at": f"2026-10-{15 + (pid % 14):02d} 09:20:00",
                                      "ref_type": "purchase", "order_no": f"PO-202610-{pid:03d}", "price": product["cost"],
                                      "operator": 2, "remark": "常规补货入库"})
        elif base_target > 0:
            b_qty = 1 + (pid % min(4, base_target))
            a_qty = base_target + b_qty
            open_month = 6 + (pid % 3)
            session_moves.append({"type": "in", "qty": a_qty, "at": f"2026-{open_month:02d}-{8 + (pid % 18):02d} 10:00:00",
                                  "ref_type": "opening", "order_no": f"OPEN-2026{open_month:02d}", "price": product["cost"],
                                  "operator": 1, "remark": "期初建账入库"})
            session_moves.append({"type": "out", "qty": b_qty, "at": f"2026-09-{5 + (pid % 23):02d} 14:30:00",
                                  "ref_type": "sale", "order_no": f"SO-202609-{pid:03d}", "price": product["price"],
                                  "operator": 2, "remark": "门店零售出库"})
        else:
            # Fully sold-out item: still keep a traceable in/out history.
            a_qty = 2 + (pid % 3)
            open_month = 6 + (pid % 3)
            session_moves.append({"type": "in", "qty": a_qty, "at": f"2026-{open_month:02d}-{8 + (pid % 18):02d} 10:00:00",
                                  "ref_type": "opening", "order_no": f"OPEN-2026{open_month:02d}", "price": product["cost"],
                                  "operator": 1, "remark": "期初建账入库"})
            session_moves.append({"type": "out", "qty": a_qty, "at": f"2026-10-{8 + (pid % 12):02d} 16:45:00",
                                  "ref_type": "sale", "order_no": f"SO-202610-{pid:03d}", "price": product["price"],
                                  "operator": 2, "remark": "售罄出库"})

        if extra_qty:
            session_moves.append({"type": "in", "qty": extra_qty, "at": _extra_at,
                                  "ref_type": "purchase", "order_no": _po_no, "ref_id": _po_id,
                                  "price": product["cost"], "operator": 2,
                                  "remark": "采购订单验收入库"})

        current = 0
        for move in session_moves:
            seq += 1
            before = current
            after = before + move["qty"] if move["type"] == "in" else before - move["qty"]
            assert after >= 0, (pid, move, before)
            moves.append({
                "seq": seq, "product_id": pid, "type": move["type"], "qty": move["qty"],
                "before": before, "after": after, "price": move["price"], "ref_type": move["ref_type"],
                "ref_id": move.get("ref_id"), "order_no": move["order_no"], "operator": move["operator"],
                "remark": move["remark"], "at": move["at"],
            })
            current = after
        assert current == product["stock"], (pid, current, product["stock"])
    return moves


def write_svg(product: dict, category_color: tuple[str, str]) -> None:
    bg, fg = category_color
    sku = product["sku"]
    label = html.escape(product["name"])
    emoji = html.escape(product["emoji"])
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="640" height="480" viewBox="0 0 640 480">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="{bg}"/>
      <stop offset="1" stop-color="#ffffff"/>
    </linearGradient>
    <pattern id="dots" width="28" height="28" patternUnits="userSpaceOnUse">
      <circle cx="2" cy="2" r="2" fill="{fg}" opacity="0.10"/>
    </pattern>
  </defs>
  <rect width="640" height="480" fill="url(#g)"/>
  <rect width="640" height="480" fill="url(#dots)"/>
  <circle cx="508" cy="96" r="110" fill="{fg}" opacity="0.08"/>
  <circle cx="96" cy="420" r="150" fill="{fg}" opacity="0.06"/>
  <rect x="70" y="74" width="500" height="332" rx="34" fill="#ffffff" opacity="0.82"/>
  <text x="320" y="288" text-anchor="middle" font-size="168">{emoji}</text>
  <text x="320" y="362" text-anchor="middle" font-family="Microsoft YaHei, Noto Sans CJK SC, sans-serif"
        font-size="26" font-weight="700" fill="#243447">{label}</text>
  <text x="320" y="398" text-anchor="middle" font-family="Consolas, monospace"
        font-size="18" fill="{fg}" letter-spacing="2">{sku}</text>
</svg>
'''
    (PRODUCT_IMAGE_DIR / f"{sku}.svg").write_text(svg, encoding="utf-8")


def build_sql() -> str:
    products = _product_map()
    moves = build_movements(products)
    cat_color = {c[0]: (c[4], c[5]) for c in CATEGORIES}
    lines: list[str] = []
    lines.append("-- 智汇仓商品与库存管理系统 初始化测试数据")
    lines.append("-- 说明：商品图片为自动生成的 SVG 示意图；embedding 由 init_db.py 调用 BGE 生成。")
    lines.append("USE smart_inventory;")
    lines.append("SET NAMES utf8mb4;")
    lines.append("")
    lines.append("-- 1. 用户（密码使用 PBKDF2-SHA256，仅供课程演示）")
    users = [
        (1, "admin", "Admin@123", "周明", "admin"),
        (2, "operator", "Oper@123", "李倩", "operator"),
        (3, "viewer", "View@123", "陈晨", "viewer"),
    ]
    lines.append("INSERT INTO users (id, username, password_hash, display_name, role, is_active, created_at) VALUES")
    values = []
    for uid, username, password, display, role in users:
        values.append(f"({uid}, {_q(username)}, {_q(_password_hash(password, username))}, {_q(display)}, {_q(role)}, 1, '2026-08-01 09:00:00')")
    lines.append(",\n".join(values) + ";")
    lines.append("")
    lines.append("-- 2. 商品分类")
    lines.append("INSERT INTO categories (id, name, icon, sort_order) VALUES")
    lines.append(",\n".join(f"({cid}, {_q(name)}, {_q(icon)}, {sort})" for cid, name, icon, sort, _bg, _fg in CATEGORIES) + ";")
    lines.append("")
    lines.append("-- 3. 供应商")
    lines.append("INSERT INTO suppliers (id, code, name, contact_name, phone, email, address, status, created_at) VALUES")
    values = []
    for sid, code, name, contact, phone, email, address, status in SUPPLIERS:
        values.append(f"({sid}, {_q(code)}, {_q(name)}, {_q(contact)}, {_q(phone)}, {_q(email)}, {_q(address)}, {_q(status)}, '2026-08-01 09:30:00')")
    lines.append(",\n".join(values) + ";")
    lines.append("")
    lines.append("-- 4. 商品（embedding 先留空，由 init_db.py 批量写入 BGE 向量）")
    cols = ("id, sku, name, category_id, supplier_id, price, cost_price, stock, safety_stock, unit, "
            "description, image_url, status, created_at, updated_at")
    lines.append(f"INSERT INTO products ({cols}) VALUES")
    values = []
    for pid, p in products.items():
        created = f"2026-08-{5 + (pid % 20):02d} 10:00:00"
        values.append("(" + ", ".join([
            str(pid), _q(p["sku"]), _q(p["name"]), str(p["cat"]), str(p["sup"]),
            f"{p['price']:.2f}", f"{p['cost']:.2f}", str(p["stock"]), str(p["safety"]), _q(p["unit"]),
            _q(p["desc"]), _q(f"/static/products/{p['sku']}.svg"), "'on_sale'", _q(created), _q(created),
        ]) + ")")
    lines.append(",\n".join(values) + ";")
    lines.append("")
    lines.append("-- 5. 采购订单及明细（前两张已入库，第三张为草稿）")
    po_totals = {}
    for po in PURCHASE_ORDERS:
        po_id, _no, _sup, _status, _by, _created, _received, _remark = po
        total = sum(qty * products[pid]["cost"] for oid, pid, qty, _ in PURCHASE_ITEMS if oid == po_id)
        po_totals[po_id] = total
    lines.append("INSERT INTO purchase_orders (id, order_no, supplier_id, status, total_amount, created_by, created_at, received_at, remark) VALUES")
    values = []
    for po_id, no, sup, status, by, created, received, remark in PURCHASE_ORDERS:
        values.append(f"({po_id}, {_q(no)}, {sup}, {_q(status)}, {po_totals[po_id]:.2f}, {by}, {_q(created)}, {_dt(received)}, {_q(remark)})")
    lines.append(",\n".join(values) + ";")
    lines.append("")
    lines.append("INSERT INTO purchase_order_items (id, order_id, product_id, quantity, unit_cost, received_qty) VALUES")
    values = []
    for idx, (po_id, pid, qty, po_ref) in enumerate(PURCHASE_ITEMS, start=1):
        received_qty = qty if po_ref in (1, 2) else 0
        values.append(f"({idx}, {po_id}, {pid}, {qty}, {products[pid]['cost']:.2f}, {received_qty})")
    lines.append(",\n".join(values) + ";")
    lines.append("")
    lines.append("-- 6. 库存流水（按时间顺序，before/after 与最终库存完全一致）")
    lines.append("INSERT INTO stock_movements (id, product_id, movement_type, quantity, before_stock, after_stock, unit_price, ref_type, ref_id, order_no, operator_id, remark, created_at) VALUES")
    values = []
    for m in moves:
        values.append("(" + ", ".join([
            str(m["seq"]), str(m["product_id"]), _q(m["type"]), str(m["qty"]), str(m["before"]), str(m["after"]),
            f"{m['price']:.2f}", _q(m["ref_type"]), str(m["ref_id"]) if m["ref_id"] is not None else "NULL",
            _q(m["order_no"]), str(m["operator"]), _q(m["remark"]), _q(m["at"]),
        ]) + ")")
    lines.append(",\n".join(values) + ";")
    lines.append("")
    lines.append("-- 7. 语义检索日志")
    lines.append("INSERT INTO search_logs (user_id, query_text, result_count, top_product_id, latency_ms, created_at) VALUES")
    lines.append(",\n".join(
        f"({uid}, {_q(q)}, {cnt}, {top}, {lat}, {_q(at)})" for uid, q, cnt, top, lat, at in SEARCH_LOG_ROWS
    ) + ";")
    lines.append("")
    lines.append("-- 8. 审计日志")
    lines.append("INSERT INTO audit_logs (user_id, username, action, entity_type, entity_id, detail, ip, created_at) VALUES")
    lines.append(",\n".join(
        f"({uid}, {_q(username)}, {_q(action)}, {_q(entity)}, {eid}, {_q(detail)}, {_q(ip)}, {_q(at)})"
        for uid, username, action, entity, eid, detail, ip, at in AUDIT_ROWS
    ) + ";")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    SQL_DIR.mkdir(parents=True, exist_ok=True)
    PRODUCT_IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    for product in _product_map().values():
        write_svg(product, (CATEGORIES[product["cat"] - 1][4], CATEGORIES[product["cat"] - 1][5]))
    sql = build_sql()
    (SQL_DIR / "seed.sql").write_text(sql, encoding="utf-8")
    print(f"Wrote {SQL_DIR / 'seed.sql'} ({len(sql)} bytes)")
    print(f"Wrote {len(PRODUCTS)} product SVGs to {PRODUCT_IMAGE_DIR}")
    moves = build_movements(_product_map())
    print(f"Movements: {len(moves)}; inbound: {sum(1 for m in moves if m['type'] == 'in')}; outbound: {sum(1 for m in moves if m['type'] == 'out')}")


if __name__ == "__main__":
    main()
