# Quick Start Guide - Database Integration

## 🚀 Get Started in 3 Steps

### Step 1️⃣: Create `.env` file

Create a file named `.env` in your project root folder with these contents:

```env
DB_USER=admin
DB_PASSWORD=neo20255
DB_HOST=neo-server-db.cwq2gkdouo5a.ap-south-1.rds.amazonaws.com
DB_PORT=3306
DB_NAME=newrozana_dbapi
```

**Important:** Don't commit this file to Git! It's already in `.gitignore`.

### Step 2️⃣: Test Your Connection

Run the test script:

```bash
python test_db_connection.py
```

Or on Windows, just double-click: **`test_db.bat`**

You should see:
```
✅ Database connection successful!
✅ Sales table loaded: XX rows
✅ Inventory table loaded: XX rows
✅ Lead times table loaded: XX rows
✅ SKU master table loaded: XX rows
```

### Step 3️⃣: Run Your Pipeline

```bash
# Use database as data source
python pipeline.py --source db

# OR continue using CSV files (default)
python pipeline.py --source csv
```

## 📋 Common Commands

```bash
# Database mode
python pipeline.py --source db

# Database with date range
python pipeline.py --source db --start-date 2024-01-01 --end-date 2024-12-31

# CSV mode (original functionality)
python pipeline.py --source csv

# Validate database data
python main.py --source db

# Test database connection
python test_db_connection.py
```

## 🆘 Troubleshooting

**Problem:** `No module named 'dotenv'`
**Solution:** Run `pip install -r requirements.txt`

**Problem:** `Can't connect to MySQL server`
**Solution:** Check your `.env` file and verify the database host is accessible

**Problem:** `Table 'xxx' doesn't exist`
**Solution:** Verify your database has tables named: `sales`, `inventory`, `lead_times`, `sku_master`

## 📚 Need More Help?

- **Detailed Guide:** See `DATABASE_SETUP.md`
- **What Changed:** See `MIGRATION_SUMMARY.md`
- **Test Script:** Run `python test_db_connection.py`

## ✅ What's Working

- ✅ Load data from MySQL database
- ✅ Load data from CSV files (original functionality preserved)
- ✅ Filter by date range (database mode)
- ✅ Connection pooling for performance
- ✅ Automatic data type conversions
- ✅ Error handling and validation

## 🎯 Key Points

1. **CSV mode still works** - Nothing breaks your existing workflow
2. **Database is optional** - Use it when you need real-time data
3. **Easy switching** - Just add `--source db` to use database
4. **Backward compatible** - All existing code and scripts work unchanged

