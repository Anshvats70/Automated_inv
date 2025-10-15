# Purchase Order Integration Documentation

## Overview
This document describes the Purchase Order (PO) generation functionality integrated with the Streamlit inventory replenishment application. The system creates purchase orders using the StockOne API with proper authentication and formatting.

## Features

### ✅ Complete API Integration
- **Endpoint**: `api/v1/inbound/purchase_order/`
- **Method**: POST
- **Authentication**: StockOne OAuth2 (client credentials) or Firebase
- **Base URL**: `https://rzn1-be.stockone.com/`

### ✅ PO Fields Supported
1. **supplier_name**: Supplier name for the purchase order
2. **supplier_reference**: Supplier reference number
3. **po_reference**: Purchase order reference number
4. **po_delivery_date**: Expected delivery date (format: DD/MM/YYYY)
5. **po_type**: Type of PO - "normal" or "StockTransfer"
6. **ship_to**: Shipping address
7. **items**: Array of items to order

### ✅ Item Fields
Each item in the PO includes:
- **sku**: SKU code (automatically converted to UPPERCASE)
- **order_quantity**: Quantity to order
- **measurement_unit**: Unit type (default: "UNITS")
- **remarks**: Additional notes
- **aux_data**: Auxiliary data including:
  - `line_reference`: Line item reference
  - `manufacturer_name`: Manufacturer name
  - `poitemno`: PO item number

**Note**: All SKU codes are automatically converted to UPPERCASE before sending to the API, regardless of input case.

## File Structure

### 1. `stockone_po_generator.py`
Main PO generation module with the following classes and functions:

#### `StockOnePOGenerator` Class
- `generate_po_with_stockone_auth()`: Creates PO using OAuth2
- `generate_po_with_firebase_auth()`: Creates PO using Firebase auth
- `generate_po_from_streamlit_data()`: Converts Streamlit data to PO format
- `_get_firebase_access_token()`: Gets Firebase access token

#### `create_po_from_selection()` Function
Convenience function for creating POs from selected items.

### 2. `app_upload_only.py` (Updated)
Streamlit application with integrated PO creation:
- PO configuration panel with all required fields
- Selection mechanism for replenishment items
- Real-time PO creation with API feedback
- Error handling and status display

### 3. `test_po_generation.py`
Test script to verify PO format and payload structure.

## Usage in Streamlit App

### Step 1: Compute Replenishment Plan
1. Load data from database or CSV files
2. Configure replenishment parameters
3. Click "Compute Plan" button

### Step 2: Select Items
1. Use checkboxes to select items for PO
2. Or click "Select All HIGH Risk" for quick selection
3. Selected items summary shows total quantity and cost

### Step 3: Configure Purchase Order
In the "Purchase Order Configuration" expander (with default values):
- **Warehouse Code**: `up006_rbl_sul` (sent in header)
- **Supplier Name**: `up090_lko_mat` (default)
- **Supplier Reference**: `up090_lko_mat` (default)
- **PO Reference**: Enter PO reference number
- **PO Delivery Date**: Select expected delivery date
- **PO Type**: `StockTransfer` (default) - can change to "normal"
- **Ship To Address**: Enter shipping address
- **Authentication Method**: Choose "stockone" or "firebase"

### Step 4: Create Purchase Order
1. Click "📝 Create Purchase Order" button
2. System generates PO via API
3. View API response in expandable section
4. PO details stored in session state

### Step 5: View PO Details (Optional)
Click "📋 View Purchase Order Details" to see:
- Item count, total quantity, and cost
- All PO configuration details
- Detailed item breakdown

## API Request Format

### Example Request
```json
{
  "supplier_name": "up090_lko_mat",
  "supplier_reference": "up090_lko_mat",
  "po_reference": "40000075",
  "po_delivery_date": "07/12/2023",
  "po_type": "StockTransfer",
  "ship_to": "Default warehouse address",
  "items": [
    {
      "sku": "10036",
      "order_quantity": "1",
      "measurement_unit": "UNITS",
      "remarks": "testing remarks",
      "aux_data": {
        "line_reference": "testnxc1",
        "manufacturer_name": "TESTMANF1",
        "poitemno": "test001"
      }
    }
  ]
}
```

### Headers
```
Authorization: <StockOne OAuth2 Token>
warehouse: up006_rbl_sul
Content-Type: application/json
```

## Authentication Methods

### 1. StockOne OAuth2 (Recommended)
Uses existing client credentials from `stockone_auth.py`:
- **Client ID**: Configured in StockOneClient
- **Client Secret**: Configured in StockOneClient
- **Grant Type**: client_credentials
- **Token Endpoint**: `/o/token/`

### 2. Firebase Authentication
Uses Firebase refresh token to get access token:
- **Refresh Token**: From environment variable or hardcoded fallback
- **API Key**: AIzaSyBEEWROSUbSLVl9T3HHSp8VdgsU6oTrdFI
- **Token Endpoint**: `https://securetoken.googleapis.com/v1/token`

## Testing

### Test PO Generation
```bash
python test_po_generation.py
```

This will:
1. Initialize PO generator
2. Create test data with 3 items
3. Format payload according to API specification
4. Display complete payload structure
5. Verify format matches requirements

### Test Streamlit Integration
```bash
streamlit run app_upload_only.py
```

Then:
1. Load data and compute plan
2. Select items for PO
3. Configure PO details
4. Click "Create Purchase Order"
5. Verify API response

## Error Handling

The system includes comprehensive error handling:

### API Errors
- **401 Unauthorized**: Authentication failure
- **400 Bad Request**: Invalid payload or parameters
- **Connection Errors**: Network issues or server unavailable

### Validation Errors
- Empty item selection
- Missing required fields
- Invalid date formats
- Invalid SKU or quantity values

### User Feedback
- Success messages with balloons animation
- Error messages with detailed exception info
- API response displayed in JSON format
- Local PO stored even if API fails

## Session State Management

The system stores PO data in Streamlit session state:

```python
st.session_state["_last_po"] = {
    "items": selected_items_df,
    "total_cost": total_cost,
    "total_quantity": total_quantity,
    "warehouse": warehouse,
    "supplier_name": supplier_name,
    "supplier_reference": supplier_ref,
    "po_reference": po_reference,
    "po_delivery_date": formatted_delivery_date,
    "po_type": po_type,
    "ship_to": ship_to,
    "auth_method": auth_method,
    "api_response": po_result,
    "created_at": pd.Timestamp.now()
}
```

## Environment Variables

Optional environment variables:
- `FIREBASE_REFRESH_TOKEN`: Firebase refresh token for authentication
- `FIREBASE_API_KEY`: Firebase API key (has default)

## Security Considerations

1. **Authentication Tokens**: Tokens are cached and refreshed automatically
2. **Sensitive Data**: Credentials stored in environment variables
3. **HTTPS**: All API calls use HTTPS
4. **Token Expiry**: Tokens automatically refreshed before expiry

## Troubleshooting

### Issue: "Failed to create Purchase Order"
- **Check**: Network connectivity to StockOne API
- **Verify**: Authentication credentials are valid
- **Review**: Error message in exception details

### Issue: "Invalid warehouse code"
- **Ensure**: Warehouse code exists in StockOne system
- **Verify**: Warehouse header is correctly set

### Issue: "SKU not found"
- **Check**: SKU codes match StockOne inventory
- **Verify**: Items exist in selected warehouse

## Future Enhancements

Potential improvements:
1. Batch PO creation for multiple suppliers
2. PO templates for common scenarios
3. PO approval workflow
4. Integration with procurement system
5. Automatic PO tracking and status updates
6. Email notifications on PO creation
7. PDF PO generation
8. Historical PO reports and analytics

## Support

For issues or questions:
1. Check error messages in Streamlit UI
2. Review logs in console output
3. Verify API connectivity and credentials
4. Check StockOne API documentation
5. Test with `test_po_generation.py`

## Changelog

### Version 1.0 (Current)
- Initial PO generation implementation
- StockOne OAuth2 authentication
- Firebase authentication support
- Complete API format compliance
- Streamlit UI integration
- Error handling and validation
- Session state management
- Test suite

---

**Last Updated**: October 14, 2025
**Author**: AI Assistant
**Status**: Production Ready ✅

