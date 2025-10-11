-- MySQL schema for Store Stockout Planner
-- Use UTC for DATETIME columns. Application should treat timestamps as UTC.

CREATE TABLE IF NOT EXISTS fact_sales (
  sales_date DATE NOT NULL,
  store_id INT NOT NULL,
  sku_id INT NOT NULL,
  qty INT NOT NULL,
  price DECIMAL(10,2) NULL,
  promo_flag TINYINT(1) NOT NULL DEFAULT 0,
  PRIMARY KEY (sales_date, store_id, sku_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Helpful composite indexes for filtering
CREATE INDEX IF NOT EXISTS idx_fact_sales_store_sku_date ON fact_sales (store_id, sku_id, sales_date);
CREATE INDEX IF NOT EXISTS idx_fact_sales_sku_date ON fact_sales (sku_id, sales_date);


CREATE TABLE IF NOT EXISTS inv_snapshot (
  as_of_ts DATETIME NOT NULL, -- UTC
  store_id INT NOT NULL,
  sku_id INT NOT NULL,
  on_hand INT NOT NULL DEFAULT 0,
  in_transit INT NOT NULL DEFAULT 0,
  PRIMARY KEY (as_of_ts, store_id, sku_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX IF NOT EXISTS idx_inv_snapshot_store_sku_ts ON inv_snapshot (store_id, sku_id, as_of_ts);


CREATE TABLE IF NOT EXISTS lead_times (
  supplier_id INT NOT NULL,
  sku_id INT NOT NULL,
  lead_time_days INT NOT NULL,
  lead_time_std DECIMAL(5,2) NULL,
  PRIMARY KEY (supplier_id, sku_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX IF NOT EXISTS idx_lead_times_sku ON lead_times (sku_id);


CREATE TABLE IF NOT EXISTS dim_sku (
  sku_id INT NOT NULL,
  category VARCHAR(128) NULL,
  brand VARCHAR(128) NULL,
  case_pack INT NULL,
  shelf_life_days INT NULL,
  moq INT NULL,
  perishable_flag TINYINT(1) NOT NULL DEFAULT 0,
  PRIMARY KEY (sku_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX IF NOT EXISTS idx_dim_sku_category ON dim_sku (category);
CREATE INDEX IF NOT EXISTS idx_dim_sku_brand ON dim_sku (brand);


