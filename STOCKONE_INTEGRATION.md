# StockOne Inventory Integration - Python

This document explains how to use the Python StockOne inventory synchronization system.

## Overview

The integration consists of two main modules:

1. **`stockone_auth.py`** - Authentication and API client
2. **`stockone_inventory_sync.py`** - Inventory synchronization logic

## Files Created

- `stockone_auth.py` - StockOne OAuth2 authentication and API client
- `stockone_inventory_sync.py` - Inventory sync functionality
- `test_stockone_sync.py` - Test script
- `STOCKONE_INTEGRATION.md` - This documentation

## Features

### Authentication (`stockone_auth.py`)

- ✅ OAuth2 client credentials flow
- ✅ Automatic token caching (10 hours validity)
- ✅ Token refresh before expiration
- ✅ Comprehensive error handling
- ✅ Async API calls support

### Inventory Sync (`stockone_inventory_sync.py`)

- ✅ Paginated inventory fetching from StockOne
- ✅ Direct inventory table storage
- ✅ Parameterized SQL queries for security
- ✅ Chunked inserts for performance
- ✅ Comprehensive logging

## Configuration

### Environment Variables

The StockOne credentials are hardcoded in `stockone_auth.py`:
- **Base URL**: `https://rzn1-be.stockone.com/`
- **Client ID**: Already configured
- **Client Secret**: Already configured

### Database Configuration

Uses your existing database configuration from `db_config.py`:
- MySQL connection via SQLAlchemy
- Same database as your inventory planner

## Usage

### Method 1: Command Line

Sync inventory for a specific user:

```bash
python stockone_inventory_sync.py <user_id>
```

Example:
```bash
python stockone_inventory_sync.py 123
```

### Method 2: Import in Your Code

```python
from stockone_inventory_sync import StockOneInventorySync

# Initialize sync
sync = StockOneInventorySync()

# Sync inventory for a user
sync.get_inventory(user_id=123)
```

### Method 3: Convenience Function

```python
from stockone_inventory_sync import sync_inventory_for_user

# One-line sync
sync_inventory_for_user(123)
```

## Testing

### Test Authentication

```bash
python stockone_auth.py
```

This will:
- Initialize the StockOne client
- Get an access token
- Display token info
- Attempt a test API call

### Test Full Sync

```bash
python test_stockone_sync.py <user_id>
```

## How It Works

### Step 1: Authentication

```python
client = StockOneClient()
# Automatically gets and caches OAuth2 token
```

### Step 2: Fetch Sorting Hub Info

```python
# Gets stockone_code from database
SELECT stockone_code FROM shorting_hubs WHERE user_id = ?
```

### Step 3: Get Product Mappings

```python
# Gets combo products and freebies
SELECT id, sku_code FROM combo_products WHERE sorting_hub_id = ?
SELECT id, sku_code FROM freebies_products WHERE sorting_hub_id = ?
```

### Step 4: Fetch Inventory (Paginated)

```python
# Loops through pages until no more data
GET /api/v1/inventory/inventory_callback/
  ?zone_type=Sellable&pagenum=1&limit=100
```

### Step 5: Upsert Inventory Data

Updates existing inventory records or creates new ones:

```sql
-- Check if record exists
SELECT id FROM inventory WHERE store_id = ? AND sku_id = ?

-- If exists: UPDATE
UPDATE inventory SET 
    as_of_ts = NOW(),
    on_hand = ?,
    in_transit = ?,
    updated_at = NOW()
WHERE store_id = ? AND sku_id = ?

-- If not exists: INSERT
INSERT INTO inventory (as_of_ts, store_id, sku_id, on_hand, in_transit, created_at, updated_at)
VALUES (NOW(), ?, ?, ?, ?, NOW(), NOW())
```

**Behavior:**
- **If (store_id, sku_id) exists**: Updates `on_hand`, `in_transit`, `as_of_ts`, `updated_at`
- **If (store_id, sku_id) doesn't exist**: Creates new record
- **Preserves**: Existing records for other stores/SKUs
- **No duplicates**: Each (store_id, sku_id) has exactly one record

**Data Mapping:**
- `store_id` = user_id (sorting hub ID)
- `sku_id` = SKU code from StockOne
- `on_hand` = available_quantity - cycle_stock_quantity
- `in_transit` = open_order_quantity
- `as_of_ts` = current timestamp

## API Endpoints Used

### Authentication
- `POST /o/token/` - Get OAuth2 access token

### Inventory
- `GET /api/v1/inventory/inventory_callback/` - Get inventory data
  - Query params: `zone_type=Sellable`, `pagenum`, `limit`
  - Header: `warehouse=<stockone_code>`

## Logging

The system uses Python's logging module:

```python
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Loggers:
# - stockone: Authentication and API calls
# - stockone_inventory: General inventory sync
# - comboproducts: Combo product updates
```

## Error Handling

### Authentication Errors (401)
- Automatically refreshes token
- Logs detailed error messages

### Bad Request Errors (400)
- Parses error arrays
- Formats SKU-specific errors
- Logs all details

### Database Errors
- Transaction rollback on failure
- Detailed error logging
- Graceful failure

## Differences from Laravel Version

### Similarities
- ✅ Same API endpoints
- ✅ Same authentication flow
- ✅ Same business logic
- ✅ Same database updates
- ✅ Same pagination

### Python Advantages
- Better typing with type hints
- More explicit error handling
- Cleaner class structure
- Easier testing

## Integration with Streamlit App

You can integrate this into your Streamlit app:

```python
import streamlit as st
from stockone_inventory_sync import sync_inventory_for_user

if st.button("Sync Inventory from StockOne"):
    with st.spinner("Syncing inventory..."):
        try:
            user_id = st.session_state.get('user_id')
            sync_inventory_for_user(user_id)
            st.success(f"✅ Inventory synced for user {user_id}")
        except Exception as e:
            st.error(f"❌ Sync failed: {e}")
```

## Scheduling Automated Syncs

### Using Cron (Linux/Mac)

```bash
# Add to crontab (crontab -e)
# Sync every hour
0 * * * * cd /path/to/project && python stockone_inventory_sync.py 123
```

### Using Task Scheduler (Windows)

Create a scheduled task to run:
```bash
python D:\rozana\automated-inv\stockone_inventory_sync.py 123
```

### Using Python Scheduler

```python
import schedule
import time
from stockone_inventory_sync import sync_inventory_for_user

def job():
    sync_inventory_for_user(123)

# Run every hour
schedule.every().hour.do(job)

while True:
    schedule.run_pending()
    time.sleep(60)
```

## Performance Considerations

### Database Performance
- Bulk updates in chunks (50 items)
- Single transaction per chunk
- Efficient CASE statements

### API Performance
- Pagination (100 items per page)
- 5-minute timeout per request
- Token caching (no repeated auth)

### Memory Usage
- Processes inventory in chunks
- No full dataset in memory
- Efficient dictionary lookups

## Troubleshooting

### "No stockone code found"
- Check `shorting_hubs` table
- Verify `user_id` exists
- Ensure `stockone_code` is set

### "401 Unauthorized"
- Token may be invalid
- Check client credentials
- Review authentication logs

### "Database connection failed"
- Verify database is running
- Check connection string
- Review database permissions

### "Empty inventory response"
- Check warehouse code
- Verify zone_type filter
- Review API logs

## Support

For issues or questions:
1. Check logs in console output
2. Review error messages
3. Test authentication separately
4. Verify database connectivity

## Next Steps

1. ✅ Test authentication: `python stockone_auth.py`
2. ✅ Test with your user_id: `python stockone_inventory_sync.py <user_id>`
3. ✅ Integrate into your Streamlit app
4. ✅ Set up automated scheduling
5. ✅ Monitor logs for errors

---

**Note**: This is a direct Python port of your Laravel `getInventory()` function with the same business logic and database structure.

