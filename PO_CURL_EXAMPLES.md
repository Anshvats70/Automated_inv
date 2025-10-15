# Purchase Order cURL Examples

## 📋 Complete cURL Command with Your Configuration

### Example 1: Normal Purchase Order (Single Item)

```bash
curl --location 'https://rzn1-be.stockone.com/api/v1/inbound/purchase_order/' \
--header 'Authorization: YOUR_OAUTH2_TOKEN_HERE' \
--header 'warehouse: up006_rbl_sul' \
--header 'Content-Type: application/json' \
--data '{
  "supplier_name": "up090_lko_mat",
  "supplier_reference": "up090_lko_mat",
  "po_reference": "PO-2025-001",
  "po_delivery_date": "15/10/2025",
  "po_type": "normal",
  "ship_to": "Warehouse Address, City, State",
  "items": [
    {
      "sku": "10036",
      "order_quantity": "100",
      "measurement_unit": "UNITS",
      "remarks": "Replenishment order - HIGH risk",
      "aux_data": {
        "line_reference": "line_1",
        "manufacturer_name": "",
        "poitemno": "item_1"
      }
    }
  ]
}'
```

### Example 2: Stock Transfer (Multiple Items)

```bash
curl --location 'https://rzn1-be.stockone.com/api/v1/inbound/purchase_order/' \
--header 'Authorization: YOUR_OAUTH2_TOKEN_HERE' \
--header 'warehouse: up006_rbl_sul' \
--header 'Content-Type: application/json' \
--data '{
  "supplier_name": "up090_lko_mat",
  "supplier_reference": "up090_lko_mat",
  "po_reference": "ST-2025-001",
  "po_delivery_date": "20/10/2025",
  "po_type": "StockTransfer",
  "ship_to": "up006_rbl_sul Warehouse",
  "items": [
    {
      "sku": "10036",
      "order_quantity": "100",
      "measurement_unit": "UNITS",
      "remarks": "Stock transfer from Lucknow",
      "aux_data": {
        "line_reference": "st_line_1",
        "manufacturer_name": "ABC Corp",
        "poitemno": "st_001"
      }
    },
    {
      "sku": "10037",
      "order_quantity": "50",
      "measurement_unit": "UNITS",
      "remarks": "Stock transfer from Lucknow",
      "aux_data": {
        "line_reference": "st_line_2",
        "manufacturer_name": "XYZ Ltd",
        "poitemno": "st_002"
      }
    },
    {
      "sku": "10038",
      "order_quantity": "75",
      "measurement_unit": "UNITS",
      "remarks": "Stock transfer from Lucknow",
      "aux_data": {
        "line_reference": "st_line_3",
        "manufacturer_name": "ABC Corp",
        "poitemno": "st_003"
      }
    }
  ]
}'
```

### Example 3: Replenishment Order from Streamlit App

```bash
curl --location 'https://rzn1-be.stockone.com/api/v1/inbound/purchase_order/' \
--header 'Authorization: YOUR_OAUTH2_TOKEN_HERE' \
--header 'warehouse: up006_rbl_sul' \
--header 'Content-Type: application/json' \
--data '{
  "supplier_name": "up090_lko_mat",
  "supplier_reference": "up090_lko_mat",
  "po_reference": "REP-2025-142",
  "po_delivery_date": "18/10/2025",
  "po_type": "normal",
  "ship_to": "Main Distribution Center",
  "items": [
    {
      "sku": "MILK_1L",
      "order_quantity": "200",
      "measurement_unit": "UNITS",
      "remarks": "High demand - perishable",
      "aux_data": {
        "line_reference": "rep_line_1",
        "manufacturer_name": "Dairy Co",
        "poitemno": "rep_001"
      }
    },
    {
      "sku": "BREAD_500G",
      "order_quantity": "150",
      "measurement_unit": "UNITS",
      "remarks": "High demand - perishable",
      "aux_data": {
        "line_reference": "rep_line_2",
        "manufacturer_name": "Bakery Ltd",
        "poitemno": "rep_002"
      }
    }
  ]
}'
```

## 🔐 How to Get OAuth2 Token

### Option 1: Using Python Script (Recommended)
```bash
python generate_po_curl.py
```
This generates a curl command with a fresh token that's valid for ~10 hours.

### Option 2: Manual Token Generation
```bash
curl --location 'https://rzn1-be.stockone.com/o/token/' \
--header 'Content-Type: application/x-www-form-urlencoded' \
--data 'client_id=l8UrLm76SyAa2DgIASfTGyCZcG3BUz2rMZvRvq4r' \
--data 'client_secret=3W1XUiCAJrciirAMjuaTzbGZdKYHFH74q6f7s7CR5gCg9Ly6vdjnHXnITVy7qeDhnBz6QbaVgGV6H23x4esKGkkfwjyk7YiBhtNuBDDZFnv8ZyamHaWKRUEZGb1cXmFg' \
--data 'grant_type=client_credentials'
```

Response:
```json
{
  "access_token": "YOUR_TOKEN_HERE",
  "expires_in": 36000,
  "token_type": "Bearer",
  "scope": "read write"
}
```

## 📝 Field Descriptions

| Field | Type | Required | Description | Example |
|-------|------|----------|-------------|---------|
| `supplier_name` | string | Yes | Supplier identifier | `up090_lko_mat` |
| `supplier_reference` | string | Yes | Supplier reference | `up090_lko_mat` |
| `po_reference` | string | Yes | PO reference number | `PO-2025-001` |
| `po_delivery_date` | string | Yes | Expected delivery (DD/MM/YYYY) | `15/10/2025` |
| `po_type` | string | Yes | "normal" or "StockTransfer" | `normal` |
| `ship_to` | string | Yes | Shipping address | `Warehouse Address` |
| `items` | array | Yes | Array of items to order | See below |

### Item Fields

| Field | Type | Required | Description | Example |
|-------|------|----------|-------------|---------|
| `sku` | string | Yes | SKU code (auto-converted to UPPERCASE) | `SKU001` |
| `order_quantity` | string | Yes | Quantity to order | `100` |
| `measurement_unit` | string | Yes | Unit type (always "UNITS") | `UNITS` |
| `remarks` | string | No | Additional notes | `High priority` |
| `aux_data.line_reference` | string | No | Line item reference | `line_1` |
| `aux_data.manufacturer_name` | string | No | Manufacturer name | `ABC Corp` |
| `aux_data.poitemno` | string | No | PO item number | `item_1` |

## ✅ Expected Response

### Success (200 OK)
```json
{
  "status": "success",
  "message": "Purchase order created successfully",
  "po_id": "PO123456",
  "po_reference": "PO-2025-001",
  "items_count": 2,
  "total_quantity": 150
}
```

### Error (400 Bad Request)
```json
{
  "status": "error",
  "message": "Invalid supplier name",
  "errors": [
    {
      "field": "supplier_name",
      "message": "Supplier not found in system"
    }
  ]
}
```

### Error (401 Unauthorized)
```json
{
  "detail": "Authentication credentials were not provided or are invalid"
}
```

## 🧪 Testing Tips

1. **Test with single item first** - Verify the format works
2. **Check token expiry** - Tokens expire after ~10 hours
3. **Verify SKU codes** - Ensure SKUs exist in StockOne
4. **SKU case doesn't matter** - All SKUs are auto-converted to UPPERCASE
5. **Validate dates** - Use DD/MM/YYYY format
6. **Check warehouse** - Verify `up006_rbl_sul` is correct

### 📝 Important Notes

- **SKU Uppercase Conversion**: All SKU codes are automatically converted to UPPERCASE before sending to the API. You can input `sku001`, `Sku001`, or `SKU001` - all will be sent as `SKU001`.

## 🚨 Common Errors

| Error | Cause | Solution |
|-------|-------|----------|
| 401 Unauthorized | Invalid/expired token | Regenerate OAuth2 token |
| 400 Bad Request | Invalid SKU | Check SKU exists in warehouse |
| 400 Bad Request | Invalid warehouse | Verify warehouse code |
| 400 Bad Request | Invalid supplier | Check supplier exists |
| 422 Validation Error | Wrong date format | Use DD/MM/YYYY |

## 📂 Quick Files Reference

- `generate_po_curl.py` - Generate curl with fresh token
- `po_curl_command.txt` - Last generated curl command
- `PO_CURL_EXAMPLE.sh` - Template curl command
- `test_po_generation.py` - Test payload structure

---

**Generated**: October 14, 2025
**API Version**: v1
**Base URL**: https://rzn1-be.stockone.com/

