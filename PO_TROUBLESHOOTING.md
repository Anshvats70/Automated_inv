# Purchase Order Troubleshooting Guide

## 🚨 Why is My PO Getting Cancelled?

This guide helps you identify and fix common issues that cause Purchase Orders to be cancelled automatically.

---

## 🔍 Most Common Issues

### 1. **Invalid Supplier for StockTransfer** ⭐ Most Common
**Problem**: When using `po_type: "StockTransfer"`, the supplier must be a valid warehouse code.

**Your Config**:
```json
{
  "supplier_name": "up090_lko_mat",
  "supplier_reference": "up090_lko_mat",
  "po_type": "StockTransfer",
  "warehouse": "up006_rbl_sul"  // in header
}
```

**Checks**:
- ✓ Is `up090_lko_mat` a valid warehouse in StockOne?
- ✓ Is it different from destination warehouse `up006_rbl_sul`?
- ✓ Is the warehouse active (not disabled)?
- ✓ Are transfers allowed between these two warehouses?

**Solution**: 
- Verify `up090_lko_mat` exists as a warehouse in StockOne dashboard
- If it's not a warehouse, change `po_type` to `"normal"` instead

---

### 2. **Invalid Warehouse Code**
**Problem**: Destination warehouse doesn't exist or is inactive.

**Check**: 
- Is `up006_rbl_sul` correct and active in StockOne?

**Solution**:
- Verify warehouse code in StockOne dashboard
- Check spelling/typos
- Ensure warehouse is not disabled

---

### 3. **SKU Not Found**
**Problem**: SKU doesn't exist in the warehouse or is inactive.

**Checks**:
- ✓ Do all SKUs exist in warehouse `up006_rbl_sul`?
- ✓ Are SKUs active (not discontinued)?
- ✓ Do SKU codes match exactly? (Note: now auto-converted to UPPERCASE)

**Solution**:
- Verify SKUs in warehouse inventory
- Check SKU status (active/inactive)
- Remove invalid SKUs from PO

---

### 4. **Insufficient Inventory (StockTransfer only)**
**Problem**: Source warehouse doesn't have enough stock to transfer.

**For StockTransfer**:
- Source warehouse (`up090_lko_mat`) must have available inventory
- Check `available_quantity` for each SKU

**Solution**:
- Verify inventory levels in source warehouse
- Reduce order quantities
- Or use `po_type: "normal"` instead

---

### 5. **Date Validation Issues**
**Problem**: Invalid or past delivery date.

**Checks**:
- ✓ Date format: DD/MM/YYYY
- ✓ Date is in the future
- ✓ Date is valid (not 31/02/2025)

**Solution**:
```python
# Correct format
po_delivery_date = "31/12/2025"  # DD/MM/YYYY

# NOT MM/DD/YYYY or YYYY-MM-DD
```

---

### 6. **Permission Issues**
**Problem**: API user doesn't have permission to create POs.

**Checks**:
- ✓ OAuth2 credentials have PO creation rights
- ✓ User has access to warehouse `up006_rbl_sul`
- ✓ User can create StockTransfer type POs

**Solution**:
- Contact StockOne admin to grant permissions
- Check API user role and permissions

---

### 7. **Order Quantity Issues**
**Problem**: Invalid quantity or MOQ not met.

**Checks**:
- ✓ Quantity is positive integer
- ✓ Quantity meets MOQ (minimum order quantity)
- ✓ Quantity doesn't exceed maximum limits

**Solution**:
- Check MOQ requirements for each SKU
- Adjust quantities accordingly

---

## 🔧 How to Debug

### Step 1: Check API Response
When PO is cancelled, check the response in Streamlit:

```json
{
  "status": "error",
  "message": "Reason for cancellation",
  "errors": [
    {
      "field": "supplier_name",
      "message": "Supplier not found"
    }
  ]
}
```

### Step 2: Run Debug Tool
```bash
python debug_po_creation.py
```

This will check:
- ✓ Authentication status
- ✓ Configuration values
- ✓ Common issues
- ✓ Recommended fixes

### Step 3: Test with Simple PO
Try creating a minimal PO:

```json
{
  "supplier_name": "up090_lko_mat",
  "supplier_reference": "up090_lko_mat",
  "po_reference": "TEST-001",
  "po_delivery_date": "31/12/2025",
  "po_type": "normal",  // ← Try 'normal' first
  "ship_to": "Test address",
  "items": [
    {
      "sku": "VALID_SKU_CODE",  // Use a known valid SKU
      "order_quantity": "1",
      "measurement_unit": "UNITS"
    }
  ]
}
```

---

## 🎯 Quick Fixes

### Fix 1: Change PO Type to "normal"
If StockTransfer is causing issues:

**In Streamlit App**:
1. Open "Purchase Order Configuration"
2. Change "PO Type" from `StockTransfer` to `normal`
3. Try creating PO again

### Fix 2: Verify Supplier/Warehouse
**Check in StockOne Dashboard**:
1. Navigate to Warehouses section
2. Search for `up090_lko_mat`
3. Verify it exists and is active
4. Check if it's configured as a supplier

### Fix 3: Use Valid Supplier Name
If `up090_lko_mat` is not valid:

**Update in Streamlit**:
1. Change "Supplier Name" to a valid supplier
2. Change "Supplier Reference" accordingly
3. Or ask your StockOne admin for the correct supplier code

### Fix 4: Check SKU Availability
**Before creating PO**:
1. Verify all SKUs exist in inventory
2. Check they're active in the system
3. Ensure they're available in the destination warehouse

---

## 📋 Checklist Before Creating PO

Use this checklist to prevent cancellations:

- [ ] Warehouse `up006_rbl_sul` exists and is active
- [ ] Supplier `up090_lko_mat` is valid (or exists as warehouse for StockTransfer)
- [ ] All SKUs exist in the warehouse
- [ ] All SKUs are active (not discontinued)
- [ ] Delivery date is in future (DD/MM/YYYY format)
- [ ] Order quantities are positive integers
- [ ] For StockTransfer: Source warehouse has sufficient stock
- [ ] API user has PO creation permissions
- [ ] Transfer is allowed between warehouses (if StockTransfer)

---

## 💡 Pro Tips

### Tip 1: Start with Normal PO
If unsure, start with `po_type: "normal"` instead of `StockTransfer`:
- Easier to troubleshoot
- Fewer validation requirements
- More flexible

### Tip 2: Test with One Item
Create PO with single item first:
- Easier to identify issues
- Faster to test
- Isolates SKU-specific problems

### Tip 3: Check Logs
Always check:
- Streamlit error messages
- Console output
- API response JSON
- Look for specific error codes

### Tip 4: Contact StockOne Support
If still having issues:
- Share the API response
- Provide PO reference number
- Include error message
- Mention warehouse and supplier codes

---

## 🆘 Getting Help

### Information to Provide:
1. **API Response** (from Streamlit "API Response" section)
2. **Configuration**:
   ```
   Warehouse: up006_rbl_sul
   Supplier: up090_lko_mat
   PO Type: StockTransfer
   ```
3. **Error Message** (exact text)
4. **SKU Codes** being ordered
5. **Quantities** requested

### Common Error Messages:

| Error | Meaning | Fix |
|-------|---------|-----|
| "Supplier not found" | Invalid supplier code | Verify supplier exists |
| "Warehouse not found" | Invalid warehouse | Check warehouse code |
| "SKU not available" | SKU doesn't exist | Verify SKU in inventory |
| "Insufficient quantity" | Not enough stock | Reduce quantity or check inventory |
| "Invalid date" | Wrong date format | Use DD/MM/YYYY |
| "Permission denied" | No access rights | Contact admin |

---

## 📞 Next Steps

1. **Run the debug tool**: `python debug_po_creation.py`
2. **Check API response** in Streamlit app
3. **Share error details** for specific help
4. **Try the quick fixes** above
5. **Contact StockOne support** if needed

---

**Last Updated**: October 14, 2025
**Need More Help?** Share the API response and we can diagnose the specific issue!

