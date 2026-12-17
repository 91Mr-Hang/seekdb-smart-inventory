-- 智汇仓：关键业务查询与 SQL 示例
-- 说明：应用中的 SQL 均使用服务端参数绑定；本文件用于报告、答辩和手工验证。
USE smart_inventory;
SET NAMES utf8mb4;

-- ---------------------------------------------------------------------------
-- 1. 基础查询：按名称 / 分类 / 价格 / 库存筛选
-- ---------------------------------------------------------------------------
SELECT p.id, p.sku, p.name, c.name AS category_name, s.name AS supplier_name,
       p.price, p.cost_price, p.stock, p.safety_stock,
       CASE WHEN p.stock = 0 THEN 'out'
            WHEN p.stock <= p.safety_stock THEN 'low'
            ELSE 'normal' END AS stock_status
FROM products p
JOIN categories c ON c.id = p.category_id
JOIN suppliers s ON s.id = p.supplier_id
WHERE p.status = 'on_sale'
  AND p.name LIKE '%台灯%'
  AND p.price BETWEEN 0 AND 200
ORDER BY p.stock ASC, p.price ASC;

-- 2. 多表 JOIN：商品 + 分类 + 供应商 + 最近一次库存流水
SELECT p.sku, p.name, c.name AS category_name, s.name AS supplier_name,
       p.stock, m.movement_type, m.quantity, m.before_stock, m.after_stock,
       m.order_no, m.created_at
FROM products p
JOIN categories c ON c.id = p.category_id
JOIN suppliers s ON s.id = p.supplier_id
LEFT JOIN stock_movements m
       ON m.id = (SELECT MAX(m2.id) FROM stock_movements m2 WHERE m2.product_id = p.id)
WHERE p.status = 'on_sale'
ORDER BY p.stock ASC
LIMIT 20;

-- 3. 聚合统计：分类库存、货值、低库存数量
SELECT c.id, c.name AS category_name,
       COUNT(p.id) AS product_count,
       COALESCE(SUM(p.stock), 0) AS stock_qty,
       ROUND(COALESCE(SUM(p.cost_price * p.stock), 0), 2) AS cost_value,
       SUM(CASE WHEN p.stock <= p.safety_stock THEN 1 ELSE 0 END) AS warning_count
FROM categories c
LEFT JOIN products p ON p.category_id = c.id AND p.status = 'on_sale'
GROUP BY c.id, c.name
ORDER BY stock_qty DESC;

-- 4. 聚合统计：近 6 个月出入库汇总
SELECT DATE_FORMAT(created_at, '%Y-%m') AS month,
       SUM(CASE WHEN movement_type = 'in'  THEN quantity ELSE 0 END) AS inbound_qty,
       SUM(CASE WHEN movement_type = 'out' THEN quantity ELSE 0 END) AS outbound_qty,
       SUM(CASE WHEN movement_type = 'in'  THEN quantity * unit_price ELSE 0 END) AS inbound_amount,
       SUM(CASE WHEN movement_type = 'out' THEN quantity * unit_price ELSE 0 END) AS outbound_amount
FROM stock_movements
GROUP BY DATE_FORMAT(created_at, '%Y-%m')
ORDER BY month;

-- 5. 低库存预警（视图）
SELECT sku, name, category_name, stock, safety_stock, unit, stock_status
FROM v_low_stock
ORDER BY CASE WHEN stock_status = 'out' THEN 0 ELSE 1 END, stock ASC;

-- 6. 供应商采购汇总（LEFT JOIN + 条件聚合）
SELECT s.code, s.name, s.status,
       COUNT(DISTINCT po.id) AS po_count,
       COALESCE(SUM(CASE WHEN po.status = 'received' THEN po.total_amount ELSE 0 END), 0) AS received_amount,
       MAX(po.received_at) AS last_received_at
FROM suppliers s
LEFT JOIN purchase_orders po ON po.supplier_id = s.id
GROUP BY s.id, s.code, s.name, s.status
ORDER BY received_amount DESC;

-- 7. 库存流水：按商品追溯 before/after
SELECT m.id, p.sku, p.name, m.movement_type, m.quantity,
       m.before_stock, m.after_stock, m.order_no, u.display_name AS operator_name,
       m.created_at
FROM stock_movements m
JOIN products p ON p.id = m.product_id
LEFT JOIN users u ON u.id = m.operator_id
WHERE p.sku = 'DORM-001'
ORDER BY m.created_at DESC, m.id DESC;

-- 8. 语义检索：将查询向量替换为 BGE 生成的 512 维字面量
--    应用中使用参数绑定，不把用户输入直接拼进 SQL。
SELECT p.id, p.sku, p.name, p.price, p.stock, p.unit,
       c.name AS category_name,
       l2_distance(p.embedding, '[0.0123, -0.0456, 0.0789, ... 共 512 维 ...]') AS distance
FROM products p
JOIN categories c ON c.id = p.category_id
WHERE p.status = 'on_sale'
  AND p.embedding IS NOT NULL
ORDER BY distance APPROXIMATE
LIMIT 12;

-- 9. 出库事务模板（应用层使用 SELECT ... FOR UPDATE + 事务）
-- BEGIN;
-- SELECT id, stock, status, price FROM products WHERE id = 1 FOR UPDATE;
-- -- 若 stock < 出库数量，ROLLBACK 并向用户返回“库存不足”
-- UPDATE products SET stock = stock - 2 WHERE id = 1;
-- INSERT INTO stock_movements
--     (product_id, movement_type, quantity, before_stock, after_stock,
--      unit_price, ref_type, order_no, operator_id, remark)
-- VALUES (1, 'out', 2, 18, 16, 89.00, 'sale', 'SO-20261126-XXXX', 2, '销售出库');
-- COMMIT;

-- 10. 角色与权限相关查询
SELECT id, username, display_name, role, is_active
FROM users
ORDER BY id;

-- 11. 智能检索日志统计
SELECT query_text, COUNT(*) AS times,
       ROUND(AVG(result_count), 1) AS avg_results,
       ROUND(AVG(latency_ms), 1) AS avg_latency_ms
FROM search_logs
GROUP BY query_text
ORDER BY times DESC, avg_latency_ms ASC
LIMIT 10;
