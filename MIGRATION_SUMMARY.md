# Database Migration Summary

## Overview
Successfully migrated the inventory replenishment system from CSV-only data loading to support both CSV and MySQL database data sources.

## What Was Changed

### New Files Created
1. **`data_loader.py`** - Unified data loading module
   - Provides `load_data()` function that works with both CSV and database
   - Handles data type conversions consistently
   - Supports filtering for database queries

2. **`test_db_connection.py`** - Database testing utility
   - Tests connection to MySQL database
   - Validates table access and structure
   - Displays sample data from each table

3. **`test_db.bat`** - Windows batch file to run database tests

4. **`DATABASE_SETUP.md`** - Comprehensive documentation
   - Setup instructions
   - Usage examples
   - Troubleshooting guide
   - Schema requirements

5. **`MIGRATION_SUMMARY.md`** - This file

### Files Modified

1. **`db_config.py`**
   - Changed `DB_PASS` to `DB_PASSWORD` for consistency

2. **`db_queries.py`**
   - Updated table names to match your database:
     - `fact_sales` → `sales`
     - `inv_snapshot` → `inventory`
     - `dim_sku` → `sku_master`
     - `lead_times` (unchanged)

3. **`pipeline.py`**
   - Added `--source` argument (csv/db)
   - Added `--start-date` and `--end-date` for database filtering
   - Integrated with `data_loader` module
   - Added dotenv support

4. **`main.py`**
   - Added `--source` argument (csv/db)
   - Added `--start-date` and `--end-date` for database filtering
   - Integrated with `data_loader` module

## Quick Start

### Step 1: Create .env File

Create a `.env` file in the project root:

```env
DB_USER=admin
DB_PASSWORD=neo20255
DB_HOST=neo-server-db.cwq2gkdouo5a.ap-south-1.rds.amazonaws.com
DB_PORT=3306
DB_NAME=newrozana_dbapi
```

### Step 2: Test Connection

```bash
python test_db_connection.py
```

or on Windows, double-click:
```
test_db.bat
```

### Step 3: Run Pipeline with Database

```bash
# Load from database
python pipeline.py --source db

# Load from database with date range
python pipeline.py --source db --start-date 2024-01-01 --end-date 2024-12-31

# Still works with CSV (default)
python pipeline.py --source csv
```

## Usage Examples

### Pipeline with Database
```bash
# Basic database usage
python pipeline.py --source db --horizon 14

# With date filters
python pipeline.py --source db --start-date 2024-01-01 --end-date 2024-12-31

# Custom output directory
python pipeline.py --source db --out-dir ./output --alpha 0.3
```

### Pipeline with CSV (Original)
```bash
# Default (CSV)
python pipeline.py

# Explicit CSV source
python pipeline.py --source csv

# Custom CSV paths
python pipeline.py --source csv --sales ./custom/sales.csv
```

### Main.py Validation
```bash
# Validate database data
python main.py --source db

# Validate CSV data
python main.py --source csv
```

### Python API
```python
from data_loader import load_data
from dotenv import load_dotenv

load_dotenv()

# Load from database
sales, inventory, lead_times, sku_master = load_data(source="db")

# Load from CSV
sales, inventory, lead_times, sku_master = load_data(source="csv")
```

## Database Schema

Your MySQL tables should have these columns:

**sales:**
- sales_date (DATE)
- store_id (INT)
- sku_id (INT)
- qty (FLOAT)
- price (FLOAT)
- promo_flag (INT)

**inventory:**
- as_of_ts (DATETIME)
- store_id (INT)
- sku_id (INT)
- on_hand (FLOAT)
- in_transit (FLOAT)

**lead_times:**
- supplier_id (VARCHAR)
- sku_id (INT)
- lead_time_days (FLOAT)
- lead_time_std (FLOAT)

**sku_master:**
- sku_id (INT)
- category (VARCHAR)
- brand (VARCHAR)
- case_pack (FLOAT)
- shelf_life_days (INT)
- moq (FLOAT)
- perishable_flag (INT)

## Benefits

1. **Flexibility** - Choose between CSV or database based on your needs
2. **Real-time Data** - Access latest data directly from production database
3. **Filtering** - Apply date and other filters at database level for efficiency
4. **Backward Compatible** - All existing CSV functionality preserved
5. **Easy Testing** - Dedicated test script to verify database setup

## Next Steps

1. ✅ Create `.env` file with your database credentials
2. ✅ Run `test_db_connection.py` to verify setup
3. ✅ Try running pipeline with `--source db`
4. ✅ Compare results with CSV mode to validate
5. ✅ Integrate into your workflow

## Backward Compatibility

All existing functionality is preserved:
- CSV mode works exactly as before
- Default is still CSV if no `--source` specified
- All existing scripts and commands work unchanged
- Only opt-in to database when you explicitly use `--source db`

## Environment Variables

Required for database mode:
- `DB_USER` - Database username
- `DB_PASSWORD` - Database password
- `DB_HOST` - Database host (e.g., RDS endpoint)
- `DB_PORT` - Database port (default: 3306)
- `DB_NAME` - Database name

Optional:
- `DB_SSL_MODE` - SSL mode for secure connections
- `DB_POOL_SIZE` - Connection pool size (default: 3)
- `DB_MAX_OVERFLOW` - Max overflow connections (default: 2)
- `DB_POOL_RECYCLE_SECS` - Connection recycle time (default: 1800)

## Troubleshooting

### Can't find .env file
- Make sure `.env` is in the project root directory (same folder as `pipeline.py`)

### Connection timeout
- Check if `DB_HOST` is accessible from your network
- Verify firewall rules allow connection to port 3306

### Table not found
- Verify table names match exactly (case-sensitive)
- Run test script to see which tables are accessible

### Permission denied
- Verify `DB_USER` has SELECT permissions on all required tables
- Check password is correct in `.env`

For more details, see `DATABASE_SETUP.md`.

