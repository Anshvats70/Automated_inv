-- Replenishment App - PostgreSQL Schema (core | ops | rpt)
-- Safe to run multiple times for idempotent setup where possible

-- 1. SCHEMAS
CREATE SCHEMA IF NOT EXISTS core;
CREATE SCHEMA IF NOT EXISTS ops;
CREATE SCHEMA IF NOT EXISTS rpt;

-- 2. EXTENSIONS (optional but useful)
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS citext;

-- 3. CORE: RBAC + config
CREATE TABLE IF NOT EXISTS core.app_user (
  id            BIGSERIAL PRIMARY KEY,
  email         CITEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,
  full_name     TEXT,
  is_active     BOOLEAN NOT NULL DEFAULT TRUE,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS core.role (
  id SMALLSERIAL PRIMARY KEY,
  name TEXT UNIQUE NOT NULL                 -- admin | buyer | viewer
);

CREATE TABLE IF NOT EXISTS core.permission (
  id SMALLSERIAL PRIMARY KEY,
  code TEXT UNIQUE NOT NULL                 -- USER_MANAGE | CONFIG_MANAGE | PO_CREATE | PO_APPROVE | REPORT_VIEW
);

CREATE TABLE IF NOT EXISTS core.role_permission (
  role_id SMALLINT REFERENCES core.role(id) ON DELETE CASCADE,
  permission_id SMALLINT REFERENCES core.permission(id) ON DELETE CASCADE,
  PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE IF NOT EXISTS core.user_role (
  user_id BIGINT REFERENCES core.app_user(id) ON DELETE CASCADE,
  role_id SMALLINT REFERENCES core.role(id) ON DELETE CASCADE,
  PRIMARY KEY (user_id, role_id)
);

CREATE TABLE IF NOT EXISTS core.user_session (
  id            BIGSERIAL PRIMARY KEY,
  user_id       BIGINT REFERENCES core.app_user(id) ON DELETE CASCADE,
  refresh_token TEXT UNIQUE NOT NULL,
  expires_at    TIMESTAMPTZ NOT NULL,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  revoked       BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS core.config_setting (
  key         TEXT PRIMARY KEY,            -- e.g. default_service_level, lead_time_days.global
  value       TEXT NOT NULL,
  scope       TEXT NOT NULL DEFAULT 'global',  -- global|facility|sku
  facility_id TEXT,
  sku_id      TEXT,
  updated_by  BIGINT REFERENCES core.app_user(id),
  updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS core.audit_log (
  id             BIGSERIAL PRIMARY KEY,
  actor_user_id  BIGINT REFERENCES core.app_user(id),
  action         TEXT NOT NULL,     -- e.g., USER_CREATE, PO_CREATE, CONFIG_UPDATE
  subject_table  TEXT NOT NULL,
  subject_id     TEXT,
  details        JSONB,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 4. MASTER DATA
CREATE TABLE IF NOT EXISTS core.facility (
  id TEXT PRIMARY KEY,             -- IND-BLR-01
  name TEXT NOT NULL,
  timezone TEXT NOT NULL DEFAULT 'Asia/Kolkata',
  is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS core.vendor (
  id TEXT PRIMARY KEY,             -- VND-ACME-001
  name TEXT NOT NULL,
  is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS core.sku (
  id TEXT PRIMARY KEY,             -- SKU-123
  name TEXT NOT NULL,
  category TEXT,
  uom TEXT NOT NULL DEFAULT 'EA',
  is_active BOOLEAN NOT NULL DEFAULT TRUE
);

-- 5. OPS: DEMAND & INVENTORY SNAPSHOTS
CREATE TABLE IF NOT EXISTS ops.demand_history (
  id BIGSERIAL PRIMARY KEY,
  facility_id TEXT REFERENCES core.facility(id),
  sku_id TEXT REFERENCES core.sku(id),
  date DATE NOT NULL,
  qty NUMERIC(14,3) NOT NULL CHECK (qty>=0),
  UNIQUE (facility_id, sku_id, date)
);

CREATE INDEX IF NOT EXISTS demand_hist_idx ON ops.demand_history (facility_id, sku_id, date);

CREATE TABLE IF NOT EXISTS ops.inventory_snapshot (
  id BIGSERIAL PRIMARY KEY,
  facility_id TEXT REFERENCES core.facility(id),
  sku_id TEXT REFERENCES core.sku(id),
  snapshot_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  on_hand NUMERIC(14,3) NOT NULL DEFAULT 0,
  incoming NUMERIC(14,3) NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS inv_snap_idx ON ops.inventory_snapshot (facility_id, sku_id, snapshot_at DESC);

-- 6. OPS: PURCHASING FLOW
CREATE TABLE IF NOT EXISTS ops.purchase_order (
  id BIGSERIAL PRIMARY KEY,
  po_number TEXT UNIQUE NOT NULL,
  facility_id TEXT REFERENCES core.facility(id),
  vendor_id TEXT REFERENCES core.vendor(id),
  status TEXT NOT NULL DEFAULT 'DRAFT',        -- DRAFT|SUBMITTED|APPROVED|CANCELLED|CLOSED
  created_by BIGINT REFERENCES core.app_user(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  submitted_at TIMESTAMPTZ,
  approved_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS po_idx ON ops.purchase_order (facility_id, vendor_id, status);

CREATE TABLE IF NOT EXISTS ops.purchase_order_line (
  id BIGSERIAL PRIMARY KEY,
  po_id BIGINT REFERENCES ops.purchase_order(id) ON DELETE CASCADE,
  sku_id TEXT REFERENCES core.sku(id),
  qty_ordered NUMERIC(14,3) NOT NULL CHECK (qty_ordered>=0),
  unit_cost  NUMERIC(14,4) NOT NULL CHECK (unit_cost>=0)
);

CREATE INDEX IF NOT EXISTS pol_idx ON ops.purchase_order_line (po_id, sku_id);

-- 7. OPS: RECEIPTS / DELIVERY PERFORMANCE
CREATE TABLE IF NOT EXISTS ops.grn_receipt (
  id BIGSERIAL PRIMARY KEY,
  po_id BIGINT REFERENCES ops.purchase_order(id) ON DELETE CASCADE,
  received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  sku_id TEXT REFERENCES core.sku(id),
  qty_received NUMERIC(14,3) NOT NULL CHECK (qty_received>=0)
);

CREATE INDEX IF NOT EXISTS grn_idx ON ops.grn_receipt (po_id, received_at);

-- 8. RPT: HELPER FUNCTIONS
CREATE OR REPLACE FUNCTION rpt.get_service_level(facility TEXT, sku TEXT, default_val NUMERIC)
RETURNS NUMERIC LANGUAGE sql AS $$
  SELECT COALESCE(
    (SELECT value::NUMERIC FROM core.config_setting
      WHERE key='default_service_level' AND scope IN ('sku','facility','global')
        AND (scope!='facility' OR facility_id=facility)
        AND (scope!='sku' OR sku_id=sku)
      ORDER BY CASE scope WHEN 'sku' THEN 1 WHEN 'facility' THEN 2 ELSE 3 END
      LIMIT 1),
    default_val
  );
$$;

CREATE OR REPLACE FUNCTION rpt.get_lead_time_days(facility TEXT, sku TEXT, default_val NUMERIC)
RETURNS NUMERIC LANGUAGE sql AS $$
  SELECT COALESCE(
    (SELECT value::NUMERIC FROM core.config_setting
      WHERE key='lead_time_days' AND scope IN ('sku','facility','global')
        AND (scope!='facility' OR facility_id=facility)
        AND (scope!='sku' OR sku_id=sku)
      ORDER BY CASE scope WHEN 'sku' THEN 1 WHEN 'facility' THEN 2 ELSE 3 END
      LIMIT 1),
    default_val
  );
$$;

-- 9. RPT: BASE VIEWS
CREATE OR REPLACE VIEW rpt.v_latest_inventory AS
SELECT DISTINCT ON (facility_id, sku_id)
  facility_id, sku_id, snapshot_at, on_hand, incoming
FROM ops.inventory_snapshot
ORDER BY facility_id, sku_id, snapshot_at DESC;

-- demand stats (avg & stddev) per SKU/facility last 90 days
CREATE OR REPLACE VIEW rpt.v_demand_stats AS
SELECT
  facility_id, sku_id,
  AVG(qty)::NUMERIC(14,4) AS avg_daily_demand,
  COALESCE(NULLIF(stddev_pop(qty),0), 0)::NUMERIC(14,4) AS std_daily_demand
FROM ops.demand_history
WHERE date >= (current_date - INTERVAL '90 days')
GROUP BY facility_id, sku_id;

-- 10. RPT: MATERIALIZED VIEWS
-- Inventory Health
CREATE MATERIALIZED VIEW IF NOT EXISTS rpt.mv_inventory_health AS
SELECT
  i.facility_id,
  i.sku_id,
  i.on_hand,
  i.incoming,
  d.avg_daily_demand,
  CASE WHEN d.avg_daily_demand > 0 THEN (i.on_hand / d.avg_daily_demand) ELSE NULL END AS days_cover
FROM rpt.v_latest_inventory i
LEFT JOIN rpt.v_demand_stats d
  ON d.facility_id=i.facility_id AND d.sku_id=i.sku_id;

CREATE INDEX IF NOT EXISTS mv_inv_health_idx ON rpt.mv_inventory_health (facility_id, sku_id);

-- Stockout Risk (Z * sigma * sqrt(L) vs on_hand+incoming)
CREATE MATERIALIZED VIEW IF NOT EXISTS rpt.mv_stockout_risk AS
WITH base AS (
  SELECT
    i.facility_id,
    i.sku_id,
    i.on_hand,
    i.incoming,
    d.avg_daily_demand,
    d.std_daily_demand,
    rpt.get_service_level(i.facility_id, i.sku_id, 0.95) AS svc_level,
    rpt.get_lead_time_days(i.facility_id, i.sku_id, 7)   AS lead_time
  FROM rpt.v_latest_inventory i
  LEFT JOIN rpt.v_demand_stats d
    ON d.facility_id=i.facility_id AND d.sku_id=i.sku_id
)
SELECT
  facility_id,
  sku_id,
  on_hand,
  incoming,
  avg_daily_demand,
  std_daily_demand,
  lead_time,
  svc_level,
  CASE
    WHEN svc_level>=0.999 THEN 3.09
    WHEN svc_level>=0.990 THEN 2.33
    WHEN svc_level>=0.975 THEN 1.96
    WHEN svc_level>=0.950 THEN 1.65
    WHEN svc_level>=0.900 THEN 1.28
    ELSE 0.84
  END AS z_score,
  (CASE
     WHEN std_daily_demand IS NULL THEN 0
     ELSE (CASE
       WHEN svc_level>=0.999 THEN 3.09
       WHEN svc_level>=0.990 THEN 2.33
       WHEN svc_level>=0.975 THEN 1.96
       WHEN svc_level>=0.950 THEN 1.65
       WHEN svc_level>=0.900 THEN 1.28
       ELSE 0.84
     END) * std_daily_demand * sqrt(GREATEST(lead_time,1))
   END) AS safety_stock,
  GREATEST((avg_daily_demand * lead_time) + 
           (CASE WHEN std_daily_demand IS NULL THEN 0 ELSE
            (CASE
              WHEN svc_level>=0.999 THEN 3.09
              WHEN svc_level>=0.990 THEN 2.33
              WHEN svc_level>=0.975 THEN 1.96
              WHEN svc_level>=0.950 THEN 1.65
              WHEN svc_level>=0.900 THEN 1.28
              ELSE 0.84
            END) * std_daily_demand * sqrt(GREATEST(lead_time,1)) END)
           - (on_hand + incoming), 0) AS projected_shortfall,
  CASE
    WHEN (on_hand + incoming) <= (avg_daily_demand * GREATEST(lead_time,1)) THEN 'HIGH'
    WHEN (on_hand + incoming) <= (avg_daily_demand * GREATEST(lead_time,1) + 0.5 * COALESCE(std_daily_demand,0)) THEN 'MEDIUM'
    ELSE 'LOW'
  END AS risk_level
FROM base;

CREATE INDEX IF NOT EXISTS mv_stockout_idx ON rpt.mv_stockout_risk (facility_id, risk_level);

-- PO Status summary
CREATE MATERIALIZED VIEW IF NOT EXISTS rpt.mv_po_status AS
SELECT
  p.vendor_id, p.facility_id, p.status,
  COUNT(*) AS po_count,
  AVG(EXTRACT(EPOCH FROM (COALESCE(p.approved_at, now()) - p.created_at))/86400.0)::NUMERIC(10,2) AS avg_cycle_days
FROM ops.purchase_order p
GROUP BY p.vendor_id, p.facility_id, p.status;

-- Supplier performance (on-time = receipt within lead_time days of PO submit)
CREATE MATERIALIZED VIEW IF NOT EXISTS rpt.mv_supplier_perf AS
WITH lead AS (
  SELECT DISTINCT vendor_id, facility_id,
         rpt.get_lead_time_days(facility_id, NULL, 7) AS lt
  FROM ops.purchase_order
)
SELECT
  p.vendor_id,
  COUNT(DISTINCT p.id) AS pos,
  COALESCE(AVG(CASE WHEN r.received_at <= p.submitted_at + (lt * INTERVAL '1 day') THEN 1 ELSE 0 END)*100, 0)::NUMERIC(5,2) AS on_time_rate
FROM ops.purchase_order p
LEFT JOIN ops.grn_receipt r ON r.po_id = p.id
LEFT JOIN lead l ON l.vendor_id=p.vendor_id AND l.facility_id=p.facility_id
GROUP BY p.vendor_id;

-- Forecast accuracy (add more tables if needed)

-- Financial impact (rough)
CREATE MATERIALIZED VIEW IF NOT EXISTS rpt.mv_financial_impact AS
SELECT
  i.facility_id,
  SUM(i.on_hand * COALESCE(pr.unit_cost, 0))::NUMERIC(18,2) AS inventory_value,
  (SUM(i.on_hand * COALESCE(pr.unit_cost, 0)) * 0.02)::NUMERIC(18,2) AS carrying_cost_estimate -- 2% monthly placeholder
FROM rpt.v_latest_inventory i
LEFT JOIN (
  SELECT sku_id, AVG(unit_cost) AS unit_cost
  FROM ops.purchase_order_line
  GROUP BY sku_id
) pr ON pr.sku_id=i.sku_id
GROUP BY i.facility_id;

-- 11. REFRESH PROC
CREATE OR REPLACE PROCEDURE rpt.refresh_all()
LANGUAGE plpgsql AS $$
BEGIN
  REFRESH MATERIALIZED VIEW CONCURRENTLY rpt.mv_inventory_health;
  REFRESH MATERIALIZED VIEW CONCURRENTLY rpt.mv_stockout_risk;
  REFRESH MATERIALIZED VIEW CONCURRENTLY rpt.mv_po_status;
  REFRESH MATERIALIZED VIEW CONCURRENTLY rpt.mv_supplier_perf;
  REFRESH MATERIALIZED VIEW CONCURRENTLY rpt.mv_financial_impact;
END; $$;

-- 12. SEED RBAC
INSERT INTO core.role(name) VALUES ('admin'),('buyer'),('viewer')
  ON CONFLICT (name) DO NOTHING;

INSERT INTO core.permission(code) VALUES
 ('USER_MANAGE'),('CONFIG_MANAGE'),('PO_CREATE'),('PO_APPROVE'),('REPORT_VIEW')
 ON CONFLICT (code) DO NOTHING;

-- Admin gets all
INSERT INTO core.role_permission(role_id, permission_id)
SELECT r.id, p.id FROM core.role r CROSS JOIN core.permission p
WHERE r.name='admin'
ON CONFLICT DO NOTHING;

-- Buyer
INSERT INTO core.role_permission(role_id, permission_id)
SELECT r.id, p.id FROM core.role r JOIN core.permission p
  ON p.code IN ('PO_CREATE','REPORT_VIEW') WHERE r.name='buyer'
ON CONFLICT DO NOTHING;

-- Viewer
INSERT INTO core.role_permission(role_id, permission_id)
SELECT r.id, p.id FROM core.role r JOIN core.permission p
  ON p.code IN ('REPORT_VIEW') WHERE r.name='viewer'
ON CONFLICT DO NOTHING;

-- 13. BASIC CONFIG DEFAULTS
INSERT INTO core.config_setting(key,value,scope,updated_by)
VALUES ('default_service_level','0.95','global',NULL)
ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value;

INSERT INTO core.config_setting(key,value,scope,updated_by)
VALUES ('lead_time_days','7','global',NULL)
ON CONFLICT (key,scope,facility_id,sku_id) DO NOTHING;

-- 2) Row-Level Security (facility-wise) helpers
CREATE TABLE IF NOT EXISTS core.user_facility_access (
  user_id BIGINT REFERENCES core.app_user(id) ON DELETE CASCADE,
  facility_id TEXT REFERENCES core.facility(id) ON DELETE CASCADE,
  PRIMARY KEY (user_id, facility_id)
);

CREATE OR REPLACE VIEW rpt.sec_inventory_health AS
  SELECT m.* FROM rpt.mv_inventory_health m
  JOIN core.user_facility_access ufa ON ufa.facility_id=m.facility_id
  WHERE ufa.user_id = current_setting('app.current_user_id')::BIGINT;

CREATE OR REPLACE VIEW rpt.sec_stockout_risk AS
  SELECT m.* FROM rpt.mv_stockout_risk m
  JOIN core.user_facility_access ufa ON ufa.facility_id=m.facility_id
  WHERE ufa.user_id = current_setting('app.current_user_id')::BIGINT;

-- 3) DB Roles & Grants (app vs. read-only) - optional quick setup
DO $$ BEGIN
  CREATE ROLE app_rw NOINHERIT LOGIN PASSWORD 'change_me'; EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN
  CREATE ROLE app_ro NOINHERIT LOGIN PASSWORD 'change_me_ro'; EXCEPTION WHEN duplicate_object THEN NULL; END $$;

GRANT USAGE ON SCHEMA core, ops, rpt TO app_rw, app_ro;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA core, ops TO app_rw;
GRANT SELECT ON ALL TABLES IN SCHEMA rpt TO app_rw, app_ro;

ALTER DEFAULT PRIVILEGES IN SCHEMA core GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO app_rw;
ALTER DEFAULT PRIVILEGES IN SCHEMA ops  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO app_rw;
ALTER DEFAULT PRIVILEGES IN SCHEMA rpt  GRANT SELECT ON TABLES TO app_rw, app_ro;

-- 4) Refresh schedule (optional)
-- Requires pg_cron extension installed by superuser
-- CREATE EXTENSION IF NOT EXISTS pg_cron;
-- SELECT cron.schedule('rpt-refresh-5min', '*/5 * * * *', $$CALL rpt.refresh_all();$$);

-- Notes:
-- - Set SET app.current_user_id = '<user_id>' on each DB session to enforce facility scoping in rpt.sec_* views.
-- - Use migrations tool (Flyway/Alembic): save this as V1__init.sql etc.

