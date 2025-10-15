# Database Setup Guide

This guide explains how to configure and use the database functionality for the automated inventory replenishment system.

## Overview

The system now supports loading data from both **CSV files** (original functionality) and **MySQL database** (new functionality). You can choose which data source to use when running the pipeline.

## Prerequisites

1. Python packages (already in `requirements.txt`):
   - SQLAlchemy >= 2.0.0
   - PyMySQL >= 1.1.0
   - python-dotenv >= 1.0.0

2. MySQL database with the following tables:
   - `sales`
   - `inventory`
   - `lead_times`
   - `sku_master`

## Database Configuration

### Step 1: Create .env File

Create a `.env` file in the project root directory with your database credentials:

```env
DB_USER=admin
DB_PASSWORD=neo20255
DB_HOST=neo-server-db.cwq2gkdouo5a.ap-south-1.rds.amazonaws.com
DB_PORT=3306
DB_NAME=newrozana_dbapi
```

**Important:** The `.env` file should NOT be committed to version control. It's already included in `.gitignore`.

### Step 2: Test Database Connection

Run the test script to verify your database connection and table access:

```bash
# On Windows
python test_db_connection.py

# On Unix/Mac
python3 test_db_connection.py
```

This will:
- Test the database connection
- Load sample data from each table
- Display column names and sample rows
- Report any errors

Expected output:
```
============================================================
DATABASE CONNECTION AND LOADING TEST
============================================================
Testing database connection...
✅ Database connection successful!

Testing table data loading...
📊 Loading sales table...
✅ Sales table loaded: 10 rows
...
```

## Usage

### 1. Using Database with Pipeline

To run the pipeline with database as data source:

```bash
# Load all data from database
python pipeline.py --source db

# Load data with date filters
python pipeline.py --source db --start-date 2024-01-01 --end-date 2024-12-31

# Specify custom output directory
python pipeline.py --source db --out-dir ./output
```

### 2. Using Database with main.py

To validate database data:

```bash
# Load and validate database data
python main.py --source db

# Load data with date filters
python main.py --source db --start-date 2024-01-01 --end-date 2024-12-31
```

### 3. Using CSV Files (Original Method)

CSV functionality is preserved. To use CSV files:

```bash
# Using pipeline
python pipeline.py --source csv

# Or simply (csv is default)
python pipeline.py

# With custom paths
python pipeline.py --source csv --sales ./data/sales.csv --inventory ./data/inventory.csv
```

## Database Schema Requirements

Your MySQL database tables should have the following structure:

### sales table
```sql
CREATE TABLE sales (
    sales_date DATE,
    store_id INT,
    sku_id INT,
    qty FLOAT,
    price FLOAT,
    promo_flag INT
);
```

### inventory table
```sql
CREATE TABLE inventory (
    as_of_ts DATETIME,
    store_id INT,
    sku_id INT,
    on_hand FLOAT,
    in_transit FLOAT
);
```

### lead_times table
```sql
CREATE TABLE lead_times (
    supplier_id VARCHAR(50),
    sku_id INT,
    lead_time_days FLOAT,
    lead_time_std FLOAT
);
```

### sku_master table
```sql
CREATE TABLE sku_master (
    sku_id INT PRIMARY KEY,
    category VARCHAR(100),
    brand VARCHAR(100),
    case_pack FLOAT,
    shelf_life_days INT,
    moq FLOAT,
    perishable_flag INT
);
```

## Python API

You can also use the data loader in your own Python scripts:

```python
from data_loader import load_data
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Load from database
sales_df, inv_df, lt_df, sku_df = load_data(source="db")

# Load from database with filters
sales_df, inv_df, lt_df, sku_df = load_data(
    source="db",
    start_date="2024-01-01",
    end_date="2024-12-31",
    stores=[1, 2, 3],
    skus=[100, 101, 102]
)

# Load from CSV
sales_df, inv_df, lt_df, sku_df = load_data(
    source="csv",
    csv_sales_path="./data/sales.csv",
    csv_inventory_path="./data/inventory.csv",
    csv_lead_times_path="./data/lead_times.csv",
    csv_sku_master_path="./data/sku_master.csv"
)
```

## Troubleshooting

### Connection Errors

**Error:** `Can't connect to MySQL server`
- **Solution:** Check if `DB_HOST` and `DB_PORT` are correct
- Verify your network can reach the database server
- Check if the database server is running

**Error:** `Access denied for user`
- **Solution:** Verify `DB_USER` and `DB_PASSWORD` are correct
- Check if the user has necessary permissions

**Error:** `Unknown database`
- **Solution:** Verify `DB_NAME` exists and is spelled correctly

### Table Not Found Errors

**Error:** `Table 'database.sales' doesn't exist`
- **Solution:** Verify table names match exactly (case-sensitive on some systems)
- Check if tables are in the correct database
- Run `SHOW TABLES;` in MySQL to list available tables

### SSL/TLS Connection Issues

If you need SSL for RDS or secure connections, set:
```env
DB_SSL_MODE=REQUIRED
```

### Performance Issues

For large datasets:
- Use date filters: `--start-date` and `--end-date`
- Consider adding database indexes on commonly filtered columns
- Adjust connection pool size:
  ```env
  DB_POOL_SIZE=5
  DB_MAX_OVERFLOW=10
  ```

## Migration from CSV to Database

1. **Test First:** Start by testing the database connection with `test_db_connection.py`
2. **Parallel Run:** Run both CSV and database modes and compare outputs
3. **Switch Default:** Once confident, you can change the default in scripts from `csv` to `db`
4. **Keep CSV Backup:** Maintain CSV exports as backup/fallback

## Files Modified

- `db_config.py` - Updated to use `DB_PASSWORD` environment variable
- `db_queries.py` - Updated table names to match your database schema
- `data_loader.py` - New unified data loading interface
- `pipeline.py` - Added `--source` argument for database support
- `main.py` - Added `--source` argument for database support
- `test_db_connection.py` - New test script for database verification

## Support

For issues or questions:
1. Check this documentation
2. Run `test_db_connection.py` to diagnose connection issues
3. Verify `.env` file configuration
4. Check database table structure matches requirements

