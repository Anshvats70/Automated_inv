# Sales Query Fix - Resolving "0 sales" Issue

## Problem
The Streamlit app was showing "Loaded 0 sales" even though you have data in your sales table.

## Root Causes Identified

### **1. Data Type Mismatch**
- **Database**: `store_id`, `sku_id` are VARCHAR(20) (strings)
- **Query**: Expected integers for IN clause filtering
- **Result**: Query failed to match string IDs

### **2. Date Format Issue**
- **Database**: `sales_date` is VARCHAR(20) 
- **Query**: Expected DATE type for date comparisons
- **Result**: Date filtering might fail

## Fixes Applied

### **1. Updated `db_queries.py`**

#### **Fixed Parameter Types:**
```python
# BEFORE: Expected integers
def load_sales(..., stores: Optional[Iterable[int]] = None, skus: Optional[Iterable[int]] = None)

# AFTER: Expect strings for VARCHAR columns
def load_sales(..., stores: Optional[Iterable[str]] = None, skus: Optional[Iterable[str]] = None)
```

#### **Fixed Tuple Conversion:**
```python
# BEFORE: Mixed types
def _as_tuple(values: Optional[Iterable[int | str]]) -> Optional[tuple]:

# AFTER: Convert all to strings for VARCHAR columns
def _as_tuple(values: Optional[Iterable[str]]) -> Optional[tuple]:
    v = tuple(str(val) for val in values)  # Convert to strings
```

#### **Fixed Date Handling:**
```python
# BEFORE: Direct date comparison
sql.append("AND sales_date >= %(start_date)s")

# AFTER: Convert VARCHAR to DATE for comparison
sql.append("AND STR_TO_DATE(sales_date, '%Y-%m-%d') >= STR_TO_DATE(%(start_date)s, '%Y-%m-%d')")
```

### **2. Created Debug Script**

**`debug_sales_query.py`** - Comprehensive debugging tool:
- ✅ Checks if sales table exists
- ✅ Shows table structure and column types
- ✅ Counts total rows in sales table
- ✅ Shows sample data
- ✅ Tests the load_sales function
- ✅ Tests direct queries if function fails
- ✅ Provides detailed error information

## Testing & Debugging

### **Run Debug Script:**
```bash
python debug_sales_query.py
```

### **Expected Output:**
```
✅ Sales table exists
Total rows in sales table: [actual count]
✅ load_sales returned [actual count] rows
```

### **If Still 0 Rows:**
The debug script will show:
- Table structure
- Sample data
- Exact error messages
- Query execution details

## Database Schema Alignment

### **Your Sales Table:**
| Column | Type | Notes |
|--------|------|-------|
| `sales_date` | VARCHAR(20) | Date as string |
| `store_id` | VARCHAR(20) | Store ID as string |
| `sku_id` | VARCHAR(20) | SKU ID as string |
| `qty` | INT(11) | Quantity as integer |
| `price` | DOUBLE(8,2) | Price as decimal |
| `promo_flag` | TINYINT(1) | Boolean flag |

### **Query Now Handles:**
- ✅ String IDs for filtering
- ✅ VARCHAR dates with proper conversion
- ✅ All data types correctly

## Next Steps

### **1. Test the Fix:**
```bash
# Debug sales table
python debug_sales_query.py

# Test Streamlit app
streamlit run app_upload_only.py
```

### **2. Expected Results:**
- ✅ Debug script shows actual row count
- ✅ Streamlit app shows "Loaded [actual count] sales"
- ✅ Sales data appears in validation and previews

### **3. If Issues Persist:**
The debug script will identify:
- Missing columns
- Data format issues
- Permission problems
- Query syntax errors

## Files Modified

- **`db_queries.py`**: Fixed parameter types and date handling
- **`debug_sales_query.py`**: New debugging tool
- **`SALES_QUERY_FIX.md`**: This documentation

## Troubleshooting Guide

### **If Debug Shows 0 Rows:**
1. Check if sales table has data: `SELECT COUNT(*) FROM sales`
2. Check column names: `DESCRIBE sales`
3. Check sample data: `SELECT * FROM sales LIMIT 5`
4. Check permissions: Ensure user can SELECT from sales table

### **If Debug Shows Data but App Shows 0:**
1. Check for date format issues
2. Check for ID format mismatches
3. Check for query parameter issues
4. Review debug script output for specific errors

The sales query should now work correctly with your VARCHAR-based schema! 🎉

