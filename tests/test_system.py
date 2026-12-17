"""End-to-end tests against a real embedded SeekDB instance.

Run:
    python -m unittest discover -s tests -v
"""
from __future__ import annotations

import gc
import re
import shutil
import tempfile
import threading
import unittest
from decimal import Decimal

import config
import db
import init_db
from app import create_app
from errors import Conflict, ValidationError
from services import inventory, products, search, suppliers


class SmartInventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.mkdtemp(prefix="smart_inv_test_")
        init_db.initialize(cls.temp_dir, reset=True, with_embeddings=True, quiet=True)
        cls.app = create_app({"TESTING": True, "SECRET_KEY": "test-secret", "DB_DIR": cls.temp_dir})
        cls.admin = db.fetch_one("SELECT id, username, role, display_name FROM users WHERE username = 'admin'")
        cls.operator = db.fetch_one("SELECT id, username, role, display_name FROM users WHERE username = 'operator'")
        cls.viewer = db.fetch_one("SELECT id, username, role, display_name FROM users WHERE username = 'viewer'")
        cls.supplier = db.fetch_one("SELECT id, code, name FROM suppliers WHERE code = 'SUP-01'")

    @classmethod
    def tearDownClass(cls):
        try:
            db.close_runtime()
        finally:
            gc.collect()
            shutil.rmtree(cls.temp_dir, ignore_errors=True)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _csrf(self, client, path="/login") -> str:
        response = client.get(path)
        match = re.search(r'name="_csrf_token" value="([^"]+)"', response.get_data(as_text=True))
        self.assertIsNotNone(match, "CSRF token missing")
        return match.group(1)

    def _login(self, username: str, password: str):
        client = self.app.test_client()
        token = self._csrf(client)
        response = client.post(
            "/login",
            data={"_csrf_token": token, "username": username, "password": password},
            follow_redirects=False,
        )
        self.assertEqual(response.status_code, 302, response.get_data(as_text=True)[:500])
        return client

    def _product_payload(self, sku: str, name: str, description: str) -> dict:
        return {
            "sku": sku, "name": name, "category_id": "1", "supplier_id": str(self.supplier["id"]),
            "price": "99.00", "cost_price": "50.00", "safety_stock": "3", "unit": "盏",
            "description": description, "status": "on_sale",
        }

    def _create_test_product(self, sku: str, name: str, description: str) -> int:
        return products.create_product(self.admin, self._product_payload(sku, name, description), "127.0.0.1")

    # ------------------------------------------------------------------
    # Catalogue + vector lifecycle
    # ------------------------------------------------------------------
    def test_01_product_create_update_and_vector_refresh(self):
        product_id = self._create_test_product(
            "TEST-901", "测试便携折叠灯",
            "可以折叠的充电台灯，放在宿舍床头看书，暖光不刺眼，不占书桌。",
        )
        row = db.fetch_one("SELECT id, stock, status, embedding IS NOT NULL AS has_vec FROM products WHERE id = %s", (product_id,))
        self.assertEqual(row["stock"], 0)
        self.assertEqual(row["status"], "on_sale")
        self.assertEqual(row["has_vec"], 1)

        result = search.semantic_search(self.viewer, "宿舍床头看书用的折叠灯", limit=8)
        ids = [item["id"] for item in result["rows"]]
        self.assertIn(product_id, ids[:3])

        payload = self._product_payload(
            "TEST-901", "测试桌面收纳盒",
            "放在宿舍书桌上收纳文具、充电线和小饰品，透明抽屉一目了然。",
        )
        products.update_product(self.admin, product_id, payload, "127.0.0.1")
        result = search.semantic_search(self.viewer, "桌面收纳文具和充电线", limit=8)
        ids = [item["id"] for item in result["rows"]]
        self.assertIn(product_id, ids[:5])
        old = search.semantic_search(self.viewer, "床头阅读折叠灯", limit=8)
        self.assertNotEqual(old["rows"][0]["id"], product_id)

        products.soft_delete(self.admin, product_id, "127.0.0.1")
        hidden = search.semantic_search(self.viewer, "桌面收纳文具和充电线", limit=20)
        self.assertNotIn(product_id, [item["id"] for item in hidden["rows"]])
        with self.assertRaises(Exception):
            products.soft_delete(self.admin, product_id, "127.0.0.1")

    def test_02_duplicate_sku_rejected(self):
        with self.assertRaises(ValidationError):
            products.create_product(
                self.admin,
                self._product_payload("DORM-001", "重复编码商品", "用于测试唯一约束。"),
                "127.0.0.1",
            )

    def test_03_supplier_validation(self):
        with self.assertRaises(ValidationError):
            suppliers.create_supplier(
                self.admin,
                {"code": "SUP-01", "name": "重复编码供应商", "status": "active"},
                "127.0.0.1",
            )
        supplier_id = suppliers.create_supplier(
            self.admin,
            {"code": "SUP-99", "name": "测试供应商", "contact_name": "测试", "status": "active"},
            "127.0.0.1",
        )
        supplier = suppliers.get_supplier(supplier_id)
        self.assertEqual(supplier["code"], "SUP-99")

    # ------------------------------------------------------------------
    # Inventory transactions
    # ------------------------------------------------------------------
    def test_10_inbound_and_outbound_are_atomic(self):
        product_id = self._create_test_product(
            "TEST-902", "测试库存商品", "用于测试采购入库和销售出库的事务一致性。"
        )
        order_id = inventory.create_purchase_order(
            self.operator, self.supplier["id"],
            [{"product_id": product_id, "quantity": 10, "unit_cost": "50.00"}],
            "测试入库", "127.0.0.1",
        )
        po = inventory.get_purchase_order(order_id)
        self.assertEqual(po["status"], "draft")
        self.assertEqual(len(po["lines"]), 1)
        result = inventory.receive_purchase_order(self.operator, order_id, "127.0.0.1")
        self.assertEqual(result["line_count"], 1)
        row = db.fetch_one("SELECT stock FROM products WHERE id = %s", (product_id,))
        self.assertEqual(row["stock"], 10)
        movements = db.fetch_all("SELECT * FROM stock_movements WHERE product_id = %s", (product_id,))
        self.assertEqual(len(movements), 1)
        self.assertEqual(movements[0]["movement_type"], "in")
        self.assertEqual(movements[0]["before_stock"], 0)
        self.assertEqual(movements[0]["after_stock"], 10)

        with self.assertRaises(Conflict):
            inventory.receive_purchase_order(self.operator, order_id, "127.0.0.1")
        row = db.fetch_one("SELECT stock FROM products WHERE id = %s", (product_id,))
        self.assertEqual(row["stock"], 10)

        out = inventory.outbound(self.operator, product_id, 3, "测试出库", "127.0.0.1")
        self.assertEqual((out["before"], out["after"]), (10, 7))
        row = db.fetch_one("SELECT stock FROM products WHERE id = %s", (product_id,))
        self.assertEqual(row["stock"], 7)
        self.assertEqual(len(db.fetch_all("SELECT id FROM stock_movements WHERE product_id = %s", (product_id,))), 2)

        before_stock = row["stock"]
        before_count = len(db.fetch_all("SELECT id FROM stock_movements WHERE product_id = %s", (product_id,)))
        with self.assertRaises(Conflict):
            inventory.outbound(self.operator, product_id, 9999, "库存不足", "127.0.0.1")
        row = db.fetch_one("SELECT stock FROM products WHERE id = %s", (product_id,))
        after_count = len(db.fetch_all("SELECT id FROM stock_movements WHERE product_id = %s", (product_id,)))
        self.assertEqual(row["stock"], before_stock)
        self.assertEqual(before_count, after_count)

    def test_11_invalid_outbound_quantity(self):
        product_id = db.fetch_one("SELECT id FROM products WHERE sku = 'DORM-001'")["id"]
        with self.assertRaises(ValidationError):
            inventory.outbound(self.operator, product_id, 0, "非法数量", "127.0.0.1")

    def test_12_po_create_with_duplicate_lines_rejected(self):
        product_id = db.fetch_one("SELECT id FROM products WHERE sku = 'DORM-001'")["id"]
        with self.assertRaises(ValidationError):
            inventory.create_purchase_order(
                self.operator, self.supplier["id"],
                [
                    {"product_id": product_id, "quantity": 1, "unit_cost": "48.00"},
                    {"product_id": product_id, "quantity": 2, "unit_cost": "48.00"},
                ],
                "重复行", "127.0.0.1",
            )

    def test_13_concurrent_outbound_does_not_oversell(self):
        product_id = self._create_test_product(
            "TEST-903", "并发测试商品", "用于验证并发出库时的行锁与库存下限。"
        )
        order_id = inventory.create_purchase_order(
            self.operator, self.supplier["id"],
            [{"product_id": product_id, "quantity": 5, "unit_cost": "10.00"}],
            "并发测试入库", "127.0.0.1",
        )
        inventory.receive_purchase_order(self.operator, order_id, "127.0.0.1")
        barrier = threading.Barrier(2)
        outcomes: list[str] = []

        def worker():
            barrier.wait(timeout=10)
            try:
                inventory.outbound(self.operator, product_id, 4, "并发出库", "127.0.0.1")
                outcomes.append("ok")
            except Conflict:
                outcomes.append("conflict")
            except Exception as exc:  # pragma: no cover
                outcomes.append(type(exc).__name__)

        threads = [threading.Thread(target=worker) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=20)
        self.assertEqual(sorted(outcomes), ["conflict", "ok"], outcomes)
        row = db.fetch_one("SELECT stock FROM products WHERE id = %s", (product_id,))
        self.assertEqual(row["stock"], 1)
        out_count = db.fetch_one(
            "SELECT COUNT(*) AS n FROM stock_movements WHERE product_id = %s AND movement_type = 'out'",
            (product_id,),
        )
        self.assertEqual(out_count["n"], 1)

    # ------------------------------------------------------------------
    # Permissions, CSRF, data exposure
    # ------------------------------------------------------------------
    def test_20_role_permissions(self):
        viewer = self._login("viewer", "View@123")
        self.assertEqual(viewer.get("/products/new").status_code, 403)
        self.assertEqual(viewer.get("/inbound").status_code, 403)
        self.assertEqual(viewer.get("/reports").status_code, 403)
        detail = viewer.get("/products/1")
        self.assertEqual(detail.status_code, 200)
        body = detail.get_data(as_text=True)
        self.assertNotIn("¥48.00", body)  # cost price must not leak to viewer

        operator = self._login("operator", "Oper@123")
        self.assertEqual(operator.get("/products/new").status_code, 403)
        self.assertEqual(operator.get("/inbound").status_code, 200)
        admin = self._login("admin", "Admin@123")
        self.assertEqual(admin.get("/audit").status_code, 200)

    def test_21_csrf_required_for_mutation(self):
        client = self._login("admin", "Admin@123")
        response = client.post(
            "/products/new",
            data={"sku": "CSRF-001", "name": "无令牌", "category_id": "1", "supplier_id": "1",
                  "price": "10", "cost_price": "5", "safety_stock": "1"},
        )
        self.assertEqual(response.status_code, 400)

    def test_22_login_failure_is_401(self):
        client = self.app.test_client()
        token = self._csrf(client)
        response = client.post(
            "/login", data={"_csrf_token": token, "username": "admin", "password": "wrong-password"},
        )
        self.assertEqual(response.status_code, 401)

    def test_23_viewer_semantic_search_only_returns_on_sale(self):
        target = db.fetch_one("SELECT id, sku, name FROM products WHERE sku = 'STUDY-007'")
        db.execute("UPDATE products SET status = 'off_sale' WHERE id = %s", (target["id"],))
        try:
            result = search.semantic_search(self.viewer, "打印标签和姓名贴的机器", limit=20)
            self.assertNotIn(target["id"], [item["id"] for item in result["rows"]])
        finally:
            db.execute("UPDATE products SET status = 'on_sale' WHERE id = %s", (target["id"],))

    # ------------------------------------------------------------------
    # Search relevance / metrics
    # ------------------------------------------------------------------
    def test_30_semantic_search_quality(self):
        cases = [
            ("适合宿舍使用的便携小台灯", "DORM-001"),
            ("给手机和电脑一起快充的充电头", "DIGI-001"),
            ("久坐腰疼，想买个靠垫", "CARE-002"),
            ("清理床单和外套上的头发", "CLEAN-001"),
            ("冬天在宿舍随时喝热水", "KITCH-005"),
        ]
        for query, expected_sku in cases:
            with self.subTest(query=query):
                result = search.semantic_search(self.viewer, query, limit=8)
                skus = [item["sku"] for item in result["rows"]]
                self.assertIn(expected_sku, skus[:5], f"{query}: {skus}")
                self.assertLess(result["latency_ms"], 5000)

    def test_31_search_logs_are_written(self):
        before = db.fetch_one("SELECT COUNT(*) AS n FROM search_logs")["n"]
        search.semantic_search(self.viewer, "测试检索日志写入")
        after = db.fetch_one("SELECT COUNT(*) AS n FROM search_logs")["n"]
        self.assertEqual(after, before + 1)

    def test_32_views_and_aggregations(self):
        category_rows = db.fetch_all("SELECT * FROM v_category_stats")
        self.assertEqual(len(category_rows), 6)
        self.assertGreater(sum(int(row["stock_qty"]) for row in category_rows), 0)
        low = db.fetch_all("SELECT * FROM v_low_stock")
        self.assertGreater(len(low), 0)
        monthly = db.fetch_all("SELECT * FROM v_monthly_flow")
        self.assertGreaterEqual(len(monthly), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
