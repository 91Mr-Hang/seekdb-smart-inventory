-- 智汇仓商品与库存管理系统
-- DBMS：SeekDB（MySQL 兼容模式，嵌入式）
-- 说明：
--   1. products 使用 HEAP 组织并建立 HNSW 向量索引，用于 512 维中文语义检索；
--   2. 业务表使用 InnoDB，外键、CHECK、唯一约束均在数据库层落实；
--   3. 金额统一使用 DECIMAL，库存使用 INT，避免浮点误差；
--   4. 字符集统一 utf8mb4，支持中文商品名和简介。

CREATE DATABASE IF NOT EXISTS smart_inventory DEFAULT CHARACTER SET utf8mb4;
USE smart_inventory;
SET NAMES utf8mb4;

DROP VIEW IF EXISTS v_product_stock;
DROP VIEW IF EXISTS v_low_stock;
DROP VIEW IF EXISTS v_monthly_flow;
DROP VIEW IF EXISTS v_category_stats;
DROP VIEW IF EXISTS v_supplier_stats;
DROP TABLE IF EXISTS audit_logs;
DROP TABLE IF EXISTS search_logs;
DROP TABLE IF EXISTS stock_movements;
DROP TABLE IF EXISTS purchase_order_items;
DROP TABLE IF EXISTS purchase_orders;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS suppliers;
DROP TABLE IF EXISTS categories;
DROP TABLE IF EXISTS users;

-- ---------------------------------------------------------------------------
-- 1. 用户与角色
-- ---------------------------------------------------------------------------
CREATE TABLE users (
    id            INT          NOT NULL AUTO_INCREMENT,
    username      VARCHAR(50)  NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    display_name  VARCHAR(50)  NOT NULL,
    role          VARCHAR(16)  NOT NULL,
    is_active     TINYINT(1)   NOT NULL DEFAULT 1,
    created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_users_username (username),
    CONSTRAINT chk_users_active CHECK (is_active IN (0, 1)),
    CONSTRAINT chk_users_role CHECK (role IN ('admin', 'operator', 'viewer'))
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

-- ---------------------------------------------------------------------------
-- 2. 商品分类与供应商
-- ---------------------------------------------------------------------------
CREATE TABLE categories (
    id         INT         NOT NULL AUTO_INCREMENT,
    name       VARCHAR(50) NOT NULL,
    icon       VARCHAR(20) NULL,
    sort_order INT         NOT NULL DEFAULT 0,
    PRIMARY KEY (id),
    UNIQUE KEY uk_categories_name (name)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

CREATE TABLE suppliers (
    id           INT          NOT NULL AUTO_INCREMENT,
    code         VARCHAR(20)  NOT NULL,
    name         VARCHAR(100) NOT NULL,
    contact_name VARCHAR(50)  NULL,
    phone        VARCHAR(30)  NULL,
    email        VARCHAR(100) NULL,
    address      VARCHAR(200) NULL,
    status       VARCHAR(16)  NOT NULL DEFAULT 'active',
    created_at   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_suppliers_code (code),
    KEY idx_suppliers_status (status),
    CONSTRAINT chk_suppliers_status CHECK (status IN ('active', 'inactive'))
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

-- ---------------------------------------------------------------------------
-- 3. 商品（含 512 维语义向量）
-- ---------------------------------------------------------------------------
CREATE TABLE products (
    id           INT           NOT NULL AUTO_INCREMENT,
    sku          VARCHAR(32)   NOT NULL,
    name         VARCHAR(120)  NOT NULL,
    category_id  INT           NOT NULL,
    supplier_id  INT           NOT NULL,
    price        DECIMAL(10,2) NOT NULL,
    cost_price   DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    stock        INT           NOT NULL DEFAULT 0,
    safety_stock INT           NOT NULL DEFAULT 0,
    unit         VARCHAR(16)   NOT NULL DEFAULT '件',
    description  TEXT          NULL,
    image_url    VARCHAR(255)  NULL,
    status       VARCHAR(16)   NOT NULL DEFAULT 'on_sale',
    embedding    VECTOR(512)   NULL,
    created_at   DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at   DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_products_sku (sku),
    KEY idx_products_category (category_id),
    KEY idx_products_supplier (supplier_id),
    KEY idx_products_status (status),
    KEY idx_products_status_stock (status, stock),
    KEY idx_products_name (name),
    CONSTRAINT fk_products_category FOREIGN KEY (category_id) REFERENCES categories (id) ON DELETE RESTRICT,
    CONSTRAINT fk_products_supplier FOREIGN KEY (supplier_id) REFERENCES suppliers (id) ON DELETE RESTRICT,
    CONSTRAINT chk_products_price CHECK (price >= 0),
    CONSTRAINT chk_products_cost CHECK (cost_price >= 0),
    CONSTRAINT chk_products_stock CHECK (stock >= 0),
    CONSTRAINT chk_products_safety CHECK (safety_stock >= 0),
    CONSTRAINT chk_products_status CHECK (status IN ('on_sale', 'off_sale')),
    VECTOR INDEX idx_products_vec (embedding) WITH (DISTANCE = l2, TYPE = hnsw, LIB = vsag)
) ORGANIZATION = HEAP DEFAULT CHARSET = utf8mb4;

-- ---------------------------------------------------------------------------
-- 4. 采购入库单
-- ---------------------------------------------------------------------------
CREATE TABLE purchase_orders (
    id           INT           NOT NULL AUTO_INCREMENT,
    order_no     VARCHAR(40)   NOT NULL,
    supplier_id  INT           NOT NULL,
    status       VARCHAR(16)   NOT NULL DEFAULT 'draft',
    total_amount DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    created_by   INT           NULL,
    created_at   DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    received_at  DATETIME      NULL,
    remark       VARCHAR(255)  NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uk_po_order_no (order_no),
    KEY idx_po_status_created (status, created_at),
    KEY idx_po_supplier (supplier_id),
    CONSTRAINT fk_po_supplier FOREIGN KEY (supplier_id) REFERENCES suppliers (id) ON DELETE RESTRICT,
    CONSTRAINT fk_po_creator FOREIGN KEY (created_by) REFERENCES users (id) ON DELETE SET NULL,
    CONSTRAINT chk_po_total CHECK (total_amount >= 0),
    CONSTRAINT chk_po_status CHECK (status IN ('draft', 'received', 'cancelled'))
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

CREATE TABLE purchase_order_items (
    id           INT           NOT NULL AUTO_INCREMENT,
    order_id     INT           NOT NULL,
    product_id   INT           NOT NULL,
    quantity     INT           NOT NULL,
    unit_cost    DECIMAL(10,2) NOT NULL,
    received_qty INT           NOT NULL DEFAULT 0,
    PRIMARY KEY (id),
    UNIQUE KEY uk_poi_order_product (order_id, product_id),
    KEY idx_poi_product (product_id),
    CONSTRAINT fk_poi_order FOREIGN KEY (order_id) REFERENCES purchase_orders (id) ON DELETE CASCADE,
    CONSTRAINT fk_poi_product FOREIGN KEY (product_id) REFERENCES products (id) ON DELETE RESTRICT,
    CONSTRAINT chk_poi_qty CHECK (quantity > 0),
    CONSTRAINT chk_poi_cost CHECK (unit_cost >= 0),
    CONSTRAINT chk_poi_received CHECK (received_qty >= 0 AND received_qty <= quantity)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

-- ---------------------------------------------------------------------------
-- 5. 库存流水（每次入库/出库都必须写一条，和库存更新在同一事务）
-- ---------------------------------------------------------------------------
CREATE TABLE stock_movements (
    id            BIGINT        NOT NULL AUTO_INCREMENT,
    product_id    INT           NOT NULL,
    movement_type VARCHAR(8)    NOT NULL,
    quantity      INT           NOT NULL,
    before_stock  INT           NOT NULL,
    after_stock   INT           NOT NULL,
    unit_price    DECIMAL(10,2) NULL,
    ref_type      VARCHAR(16)   NOT NULL DEFAULT 'purchase',
    ref_id        INT           NULL,
    order_no      VARCHAR(40)   NULL,
    operator_id   INT           NULL,
    remark        VARCHAR(255)  NULL,
    created_at    DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_mov_product_time (product_id, created_at),
    KEY idx_mov_type_time (movement_type, created_at),
    KEY idx_mov_order_no (order_no),
    CONSTRAINT fk_mov_product FOREIGN KEY (product_id) REFERENCES products (id) ON DELETE RESTRICT,
    CONSTRAINT fk_mov_operator FOREIGN KEY (operator_id) REFERENCES users (id) ON DELETE SET NULL,
    CONSTRAINT chk_mov_type CHECK (movement_type IN ('in', 'out')),
    CONSTRAINT chk_mov_ref CHECK (ref_type IN ('opening', 'purchase', 'sale')),
    CONSTRAINT chk_mov_qty CHECK (quantity > 0),
    CONSTRAINT chk_mov_before CHECK (before_stock >= 0),
    CONSTRAINT chk_mov_after CHECK (after_stock >= 0),
    CONSTRAINT chk_mov_balance CHECK (
        (movement_type = 'in'  AND after_stock = before_stock + quantity) OR
        (movement_type = 'out' AND after_stock = before_stock - quantity)
    )
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

-- ---------------------------------------------------------------------------
-- 6. 智能检索日志与审计日志
-- ---------------------------------------------------------------------------
CREATE TABLE search_logs (
    id             BIGINT       NOT NULL AUTO_INCREMENT,
    user_id        INT          NULL,
    query_text     VARCHAR(200) NOT NULL,
    result_count   INT          NOT NULL DEFAULT 0,
    top_product_id INT          NULL,
    latency_ms     INT          NOT NULL DEFAULT 0,
    created_at     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_search_time (created_at),
    KEY idx_search_user (user_id),
    CONSTRAINT fk_search_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE SET NULL,
    CONSTRAINT fk_search_top_product FOREIGN KEY (top_product_id) REFERENCES products (id) ON DELETE SET NULL,
    CONSTRAINT chk_search_count CHECK (result_count >= 0),
    CONSTRAINT chk_search_latency CHECK (latency_ms >= 0)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

CREATE TABLE audit_logs (
    id          BIGINT       NOT NULL AUTO_INCREMENT,
    user_id     INT          NULL,
    username    VARCHAR(50)  NULL,
    action      VARCHAR(40)  NOT NULL,
    entity_type VARCHAR(40)  NULL,
    entity_id   INT          NULL,
    detail      TEXT         NULL,
    ip          VARCHAR(45)  NULL,
    created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_audit_time (created_at),
    KEY idx_audit_user (user_id),
    KEY idx_audit_action (action),
    CONSTRAINT fk_audit_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE SET NULL
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4;

-- ---------------------------------------------------------------------------
-- 7. 视图：面向报表和页面查询的只读视图
-- ---------------------------------------------------------------------------
CREATE VIEW v_product_stock AS
SELECT
    p.id,
    p.sku,
    p.name,
    p.category_id,
    c.name AS category_name,
    c.icon AS category_icon,
    p.supplier_id,
    s.name AS supplier_name,
    p.price,
    p.cost_price,
    p.stock,
    p.safety_stock,
    p.unit,
    p.status,
    CASE
        WHEN p.stock = 0 THEN 'out'
        WHEN p.stock <= p.safety_stock THEN 'low'
        ELSE 'normal'
    END AS stock_status,
    ROUND(p.price * p.stock, 2) AS retail_value,
    ROUND(p.cost_price * p.stock, 2) AS cost_value
FROM products p
JOIN categories c ON c.id = p.category_id
JOIN suppliers s ON s.id = p.supplier_id;

CREATE VIEW v_low_stock AS
SELECT
    p.id,
    p.sku,
    p.name,
    p.category_id,
    c.name AS category_name,
    p.supplier_id,
    s.name AS supplier_name,
    p.price,
    p.cost_price,
    p.stock,
    p.safety_stock,
    p.unit,
    CASE
        WHEN p.stock = 0 THEN 'out'
        ELSE 'low'
    END AS stock_status
FROM products p
JOIN categories c ON c.id = p.category_id
JOIN suppliers s ON s.id = p.supplier_id
WHERE p.status = 'on_sale' AND p.stock <= p.safety_stock;

CREATE VIEW v_monthly_flow AS
SELECT
    DATE_FORMAT(created_at, '%Y-%m') AS month,
    SUM(CASE WHEN movement_type = 'in' THEN quantity ELSE 0 END) AS inbound_qty,
    SUM(CASE WHEN movement_type = 'out' THEN quantity ELSE 0 END) AS outbound_qty,
    SUM(CASE WHEN movement_type = 'in' THEN quantity * COALESCE(unit_price, 0) ELSE 0 END) AS inbound_amount,
    SUM(CASE WHEN movement_type = 'out' THEN quantity * COALESCE(unit_price, 0) ELSE 0 END) AS outbound_amount
FROM stock_movements
GROUP BY DATE_FORMAT(created_at, '%Y-%m');

CREATE VIEW v_category_stats AS
SELECT
    c.id AS category_id,
    c.name AS category_name,
    COUNT(p.id) AS product_count,
    COALESCE(SUM(p.stock), 0) AS stock_qty,
    ROUND(COALESCE(SUM(p.cost_price * p.stock), 0), 2) AS stock_cost_value,
    SUM(CASE WHEN p.stock <= p.safety_stock AND p.status = 'on_sale' THEN 1 ELSE 0 END) AS low_stock_count
FROM categories c
LEFT JOIN products p ON p.category_id = c.id
GROUP BY c.id, c.name;

CREATE VIEW v_supplier_stats AS
SELECT
    s.id AS supplier_id,
    s.code,
    s.name AS supplier_name,
    s.status,
    COUNT(DISTINCT po.id) AS po_count,
    COALESCE(SUM(CASE WHEN po.status = 'received' THEN po.total_amount ELSE 0 END), 0) AS received_amount,
    MAX(po.received_at) AS last_received_at
FROM suppliers s
LEFT JOIN purchase_orders po ON po.supplier_id = s.id
GROUP BY s.id, s.code, s.name, s.status;

