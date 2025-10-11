## Store Stockout Planner (Offline, Python)

This is a minimal, offline MVP to generate a replenishment plan from local CSVs.

### Inputs (CSV files under `data/`)
- `sales.csv`: `sales_date,store_id,sku_id,qty,price,promo_flag`
- `inventory.csv`: `as_of_ts,store_id,sku_id,on_hand,in_transit`
- `lead_times.csv`: `supplier_id,sku_id,lead_time_days,lead_time_std`
- `sku_master.csv`: `sku_id,category,brand,case_pack,shelf_life_days,moq,perishable_flag`

### Output
- `replenishment_plan.csv` with columns:
  `store_id,sku_id,lead_time_days,on_hand,in_transit,mu_L,sigma_L,safety_stock,ROP,stock,ROQ,stockout_in_days`

### Environment
- Python 3.10+
- Offline only; minimal dependencies: pandas, numpy, streamlit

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
streamlit run streamlit_app.py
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


