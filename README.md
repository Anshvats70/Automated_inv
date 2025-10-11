## Store Stockout Planner (CSV or MySQL/RDS)

This app generates a replenishment plan from either local CSVs or a MySQL (AWS RDS) database, while keeping the same UI and business logic.

### Inputs
You can provide data via CSVs or via MySQL (AWS RDS).

CSV files under `data/`:
- `sales.csv`: `sales_date,store_id,sku_id,qty,price,promo_flag`
- `inventory.csv`: `as_of_ts,store_id,sku_id,on_hand,in_transit`
- `lead_times.csv`: `supplier_id,sku_id,lead_time_days,lead_time_std`
- `sku_master.csv`: `sku_id,category,brand,case_pack,shelf_life_days,moq,perishable_flag`

### Output
- `replenishment_plan.csv` with columns:
  `store_id,sku_id,lead_time_days,on_hand,in_transit,mu_L,sigma_L,safety_stock,ROP,stock,ROQ,stockout_in_days`

### Environment
- Python 3.10+
- Dependencies: `streamlit`, `pandas`, `numpy`, `SQLAlchemy`, `PyMySQL`, `python-dotenv`

### Setup (macOS/Linux)
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Run (CLI)
```bash
python pipeline.py \
  --sales ./data/sales.csv \
  --inventory ./data/inventory.csv \
  --lead-times ./data/lead_times.csv \
  --sku-master ./data/sku_master.csv \
  --out-dir ./out \
  --horizon 14
```

### Run (UI)
```bash
streamlit run app.py --server.port=${APP_PORT:-8501}
```

Notes:
- `--service-level` is mapped to z-scores for common values (0.90, 0.95, 0.975, 0.99). Other values default to 0.95.
- `--alpha` is the smoothing factor for Single Exponential Smoothing (SES). If there is insufficient history, the simple mean is used.
- Lead time variability and daily demand variability are combined via the standard Normal approximation:
  - \(\mu_L = \mu_d \cdot E[L]\)
  - \(\sigma_L = \sqrt{E[L]\cdot \sigma_d^2 + (\mu_d^2) \cdot Var(L)}\)
  - Safety stock = \(z \cdot \sigma_L\)
  - ROP = \(\mu_L + SS\)
  - ROQ = max(ROP - stock, 0), rounded up to MOQ and `case_pack`.

### Example data
Sample CSVs are provided in `data/` so you can run immediately. Replace with your real data while preserving column names.

### MySQL/RDS setup
1. Create a MySQL database (RDS recommended). Apply the schema:
   ```sql
   -- See schema_mysql.sql in this repo
   ```
2. Load your data into the following tables:
   - `fact_sales (sales_date DATE, store_id INT, sku_id INT, qty INT, price DECIMAL(10,2), promo_flag TINYINT(1))`
   - `inv_snapshot (as_of_ts DATETIME, store_id INT, sku_id INT, on_hand INT, in_transit INT)`
   - `lead_times (supplier_id INT, sku_id INT, lead_time_days INT, lead_time_std DECIMAL(5,2))`
   - `dim_sku (sku_id INT PRIMARY KEY, category VARCHAR(128), brand VARCHAR(128), case_pack INT, shelf_life_days INT, moq INT, perishable_flag TINYINT(1))`

3. Configure environment variables (or a `.env` file):
   ```bash
   DB_HOST=your-rds-endpoint.rds.amazonaws.com
   DB_PORT=3306
   DB_NAME=sample_planner
   DB_USER=readonly_user
   DB_PASS=change_me
   # Optional TLS (recommended on RDS). Enabling sets a TLS connection using system CA store.
   # DB_SSL_MODE=VERIFY_IDENTITY
   APP_PORT=8501
   ```

4. Security/IAM guidance (minimal):
   - Use a read-only DB user. Do not grant write or DDL privileges to the app.
   - Restrict inbound rules on the RDS security group to your IPs/VPC only.
   - Prefer TLS when connecting. Do not log or print secrets.
   - Rotate credentials and store them in a secret manager if possible.

### Switching CSV vs DB in the UI
- Open the sidebar and select “Data Source: CSV” or “MySQL”.
- If you upload CSV files, they take precedence over DB, regardless of the toggle.
- For MySQL, you can set a date range and optional store/SKU filters; the app will query MySQL using parameterized SQL and apply a safety LIMIT.

### Timezone
- Use UTC for timestamps in the DB (`inv_snapshot.as_of_ts`). The UI and the computation assume UTC.


