# Database Schema Alignment Fix

## Problem Identified
The validation logic was expecting `store_id` and `sku_id` to be **integer** columns, but your actual database schema shows these are **VARCHAR(20)** (string) columns.

## Database Schema Analysis

Based on your table structures:

### **Sales Table**
- `sales_date`: VARCHAR(20) - *Note: Should be DATE type in database*
- `store_id`: VARCHAR(20) ✅
- `sku_id`: VARCHAR(20) ✅  
- `qty`: INT(11) ✅
- `price`: DOUBLE(8,2) ✅
- `promo_flag`: TINYINT(1) ✅

### **Inventory Table**
- `as_of_ts`: TIMESTAMP ✅
- `store_id`: VARCHAR(20) ✅
- `sku_id`: VARCHAR(20) ✅
- `on_hand`: INT(11) ✅
- `in_transit`: INT(11) ✅

### **Lead Times Table**
- `supplier_id`: VARCHAR(20) ✅
- `sku_id`: VARCHAR(20) ✅
- `lead_time_days`: INT(11) ✅
- `lead_time_std`: DOUBLE(8,3) ✅

### **SKU Master Table**
- `sku_id`: VARCHAR(20) ✅
- `category`: VARCHAR(20) ✅
- `brand`: VARCHAR(20) ✅
- `case_pack`: INT(11) ✅
- `shelf_life_days`: INT(11) ✅
- `moq`: INT(11) ✅
- `perishable_flag`: TINYINT(1) ✅

## Fixes Applied

### 1. Updated `utils_validation.py`

**Before:**
```python
# Tried to coerce store_id and sku_id as integers
out = _coerce_numeric(out, ["store_id", "sku_id", "qty", "promo_flag"], "int", name)
```

**After:**
```python
# Keep store_id and sku_id as strings (VARCHAR), only coerce actual numeric columns
out = _coerce_numeric(out, ["qty", "promo_flag"], "int", name)
```

### 2. Updated `data_loader.py`

**Before:**
```python
# Tried to convert string IDs to numbers
sales["store_id"] = pd.to_numeric(sales["store_id"], errors="coerce")
```

**After:**
```python
# Keep string IDs as strings, only convert actual numeric columns
sales["qty"] = pd.to_numeric(sales["qty"], errors="coerce").fillna(0).astype(float)
sales["promo_flag"] = pd.to_numeric(sales["promo_flag"], errors="coerce").fillna(0).astype(int)
```

## Data Type Mapping

| Column | Database Type | Python Type | Validation |
|--------|---------------|-------------|------------|
| `store_id` | VARCHAR(20) | string | Keep as string ✅ |
| `sku_id` | VARCHAR(20) | string | Keep as string ✅ |
| `supplier_id` | VARCHAR(20) | string | Keep as string ✅ |
| `qty` | INT(11) | int | Validate as numeric ✅ |
| `price` | DOUBLE(8,2) | float | Validate as numeric ✅ |
| `on_hand` | INT(11) | int | Validate as numeric ✅ |
| `in_transit` | INT(11) | int | Validate as numeric ✅ |
| `lead_time_days` | INT(11) | int | Validate as numeric ✅ |
| `lead_time_std` | DOUBLE(8,3) | float | Validate as numeric ✅ |
| `case_pack` | INT(11) | int | Validate as numeric ✅ |
| `shelf_life_days` | INT(11) | int | Validate as numeric ✅ |
| `moq` | INT(11) | int | Validate as numeric ✅ |
| `promo_flag` | TINYINT(1) | int | Validate as 0/1 ✅ |
| `perishable_flag` | TINYINT(1) | int | Validate as 0/1 ✅ |

## Expected Results

### ✅ **Now Working:**
- String IDs (`store_id`, `sku_id`, `supplier_id`) are kept as strings
- Numeric columns are properly validated
- No more "Non-numeric values in integer column" errors
- Data loading matches actual database schema

### ✅ **Validation Status:**
- **Schema**: Validates required columns exist ✅
- **Types**: Validates numeric columns are numeric (strings stay strings) ✅
- **Values**: Validates ranges and constraints for numeric fields ✅

### ✅ **Data Processing:**
- String IDs preserved for joins and lookups
- Numeric values properly converted and validated
- Missing values handled with appropriate defaults

## Testing

### **Test the fix:**
```bash
# Test validation with correct data types
python test_validation_fix.py

# Test database connection and loading
python test_db_connection.py

# Run the Streamlit app
streamlit run app_upload_only.py
```

### **Expected behavior:**
1. ✅ Green "Database connection active" status
2. ✅ Successful data sync from database
3. ✅ All validation statuses show green checkmarks
4. ✅ No more schema/type validation errors
5. ✅ Data previews display correctly with proper types
6. ✅ Compute button becomes enabled

## Files Modified

- **`utils_validation.py`**: Updated type coercion to match database schema
- **`data_loader.py`**: Updated data processing to preserve string IDs
- **`SCHEMA_ALIGNMENT_FIX.md`**: This documentation

## Key Changes Summary

1. **String IDs**: `store_id`, `sku_id`, `supplier_id` now kept as strings
2. **Numeric Fields**: Only actual numeric columns are coerced to numbers
3. **Validation**: Schema validation now matches actual database structure
4. **Data Loading**: Both CSV and database loading handle types consistently

The system now correctly handles your actual database schema with VARCHAR string IDs! 🎉
