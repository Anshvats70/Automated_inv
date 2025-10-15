# Purchase Order - Quick Reference

## 🎯 Default Configuration

### Key Values
```
Supplier Name:      up090_lko_mat
Supplier Reference: up090_lko_mat
Warehouse (Header): up006_rbl_sul
```

### API Details
```
Endpoint: POST /api/v1/inbound/purchase_order/
Base URL: https://rzn1-be.stockone.com/
Auth:     StockOne OAuth2 Token
```

## 📋 Complete API Call

### Headers
```http
Authorization: <StockOne OAuth2 Token>
warehouse: up006_rbl_sul
Content-Type: application/json
```

### Request Body
```json
{
  "supplier_name": "up090_lko_mat",
  "supplier_reference": "up090_lko_mat",
  "po_reference": "<user_input>",
  "po_delivery_date": "DD/MM/YYYY",
  "po_type": "StockTransfer",
  "ship_to": "<user_input>",
  "items": [
    {
      "sku": "SKU_CODE",
      "order_quantity": "QUANTITY",
      "measurement_unit": "UNITS",
      "remarks": "",
      "aux_data": {
        "line_reference": "line_1",
        "manufacturer_name": "",
        "poitemno": "item_1"
      }
    }
  ]
}
```

## 🚀 Usage Steps

### In Streamlit App:

1. **Compute Plan**
   - Load data → Configure → Compute Plan

2. **Select Items**
   - Check items or "Select All HIGH Risk"

3. **Configure PO** (defaults pre-filled)
   - Supplier: `up090_lko_mat` ✓
   - Warehouse: `up006_rbl_sul` ✓
   - PO Type: `StockTransfer` ✓
   - Add: PO Reference, Date, Address

4. **Create PO**
   - Click "Create Purchase Order"
   - View API response

## ✅ What's Automated

- ✓ Supplier name/reference (defaults to `up090_lko_mat`)
- ✓ Warehouse header (set to `up006_rbl_sul`)
- ✓ Authentication (OAuth2 token auto-handled)
- ✓ Item formatting (SKU, quantity from selection)
- ✓ **SKU uppercase conversion** (all SKUs converted to UPPERCASE)
- ✓ Aux data (line refs, item numbers auto-generated)

## 📝 What User Provides

- PO Reference Number
- Delivery Date
- PO Type (normal/StockTransfer)
- Shipping Address
- Item Selection (from replenishment plan)

## 🧪 Test Command

```bash
python test_po_generation.py
```

Shows complete payload structure with defaults.

## 📞 Quick Troubleshooting

| Issue | Solution |
|-------|----------|
| Auth Failed | Check StockOne credentials in `stockone_auth.py` |
| Invalid Warehouse | Verify `up006_rbl_sul` exists in StockOne |
| Invalid Supplier | Verify `up090_lko_mat` exists in StockOne |
| SKU Not Found | Check SKU codes in replenishment plan |
| Network Error | Check internet connection & API availability |

## 📂 Key Files

- `stockone_po_generator.py` - PO generation logic
- `app_upload_only.py` - Streamlit UI with PO feature
- `test_po_generation.py` - Test script
- `PURCHASE_ORDER_INTEGRATION.md` - Full documentation

---

**Last Updated**: October 14, 2025
**Configuration**: Production Ready ✅

