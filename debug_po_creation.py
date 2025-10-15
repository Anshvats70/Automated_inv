"""
Debug Purchase Order Creation Issues
This script helps identify why POs are getting cancelled
"""
import json
from stockone_po_generator import StockOnePOGenerator
from stockone_auth import StockOneClient

def debug_po_creation():
    """Debug PO creation to identify cancellation issues"""
    
    print("=" * 80)
    print("PURCHASE ORDER DEBUG TOOL")
    print("=" * 80)
    print()
    
    # Initialize clients
    print("1. Checking Authentication...")
    try:
        client = StockOneClient()
        token = client._access_token
        print(f"   ✓ OAuth2 Token acquired: {token[:30]}...")
        print(f"   ✓ Token type: {type(token)}")
        print(f"   ✓ Token length: {len(token)} characters")
    except Exception as e:
        print(f"   ✗ Authentication failed: {e}")
        return
    
    print()
    print("2. Checking Configuration...")
    config = {
        "warehouse": "up006_rbl_sul",
        "supplier_name": "up090_lko_mat",
        "supplier_reference": "up090_lko_mat",
        "po_type": "StockTransfer"
    }
    
    for key, value in config.items():
        print(f"   ✓ {key}: {value}")
    
    print()
    print("3. Common Cancellation Reasons:")
    print()
    print("   ❌ POSSIBLE ISSUES:")
    print("   -------------------")
    print("   1. Invalid Warehouse Code")
    print("      - Check: 'up006_rbl_sul' exists in StockOne system")
    print("      - Verify: Warehouse is active and not disabled")
    print()
    
    print("   2. Invalid Supplier")
    print("      - Check: 'up090_lko_mat' exists as a valid supplier")
    print("      - Verify: Supplier is approved and active")
    print("      - Note: For StockTransfer, supplier should be another warehouse")
    print()
    
    print("   3. SKU Issues")
    print("      - Check: All SKUs exist in warehouse 'up006_rbl_sul'")
    print("      - Verify: SKUs are active and not discontinued")
    print("      - Ensure: SKU codes match exactly (now auto-converted to UPPERCASE)")
    print()
    
    print("   4. Stock Transfer Specific Issues")
    print("      - Source warehouse: Must have sufficient inventory")
    print("      - Destination warehouse: Must be valid and active")
    print("      - Transfer rules: Check if transfers are allowed between warehouses")
    print()
    
    print("   5. Quantity/Validation Issues")
    print("      - Order quantity: Must be positive integer")
    print("      - MOQ: Check minimum order quantity requirements")
    print("      - Max quantity: Check if there's a maximum limit")
    print()
    
    print("   6. Date Issues")
    print("      - Delivery date: Must be in future (DD/MM/YYYY format)")
    print("      - Date validation: Check if date is valid business day")
    print()
    
    print("   7. Permission Issues")
    print("      - User permissions: Check if API user has PO creation rights")
    print("      - Warehouse access: Verify API user can access warehouse")
    print()
    
    print("=" * 80)
    print("4. RECOMMENDED CHECKS:")
    print("=" * 80)
    print()
    
    print("   A. Verify Warehouse and Supplier in StockOne:")
    print("      - Login to StockOne dashboard")
    print("      - Check if 'up006_rbl_sul' warehouse exists")
    print("      - Check if 'up090_lko_mat' exists as valid supplier/warehouse")
    print()
    
    print("   B. Check API Response:")
    print("      - Look for error messages in API response")
    print("      - Check 'status', 'message', 'errors' fields")
    print("      - Review cancellation reason if provided")
    print()
    
    print("   C. Review Logs:")
    print("      - Check Streamlit app error messages")
    print("      - Review console output for API errors")
    print("      - Look for validation failures")
    print()
    
    print("   D. Test with Minimal PO:")
    print("      - Try creating PO with single item")
    print("      - Use known valid SKU")
    print("      - Test with 'normal' type instead of 'StockTransfer'")
    print()
    
    print("=" * 80)
    print("5. DIAGNOSTIC TEST:")
    print("=" * 80)
    print()
    
    # Create a minimal test payload
    test_payload = {
        "supplier_name": "up090_lko_mat",
        "supplier_reference": "up090_lko_mat",
        "po_reference": "DEBUG-TEST-001",
        "po_delivery_date": "31/12/2025",
        "po_type": "StockTransfer",
        "ship_to": "up006_rbl_sul warehouse",
        "items": [
            {
                "sku": "TEST001",
                "order_quantity": "1",
                "measurement_unit": "UNITS",
                "remarks": "Debug test",
                "aux_data": {
                    "line_reference": "debug_1",
                    "manufacturer_name": "",
                    "poitemno": "debug_001"
                }
            }
        ]
    }
    
    print("Test Payload Structure:")
    print(json.dumps(test_payload, indent=2))
    print()
    
    print("=" * 80)
    print("6. NEXT STEPS:")
    print("=" * 80)
    print()
    print("   1. Copy the API response from Streamlit app")
    print("   2. Look for these fields:")
    print("      - status")
    print("      - message")
    print("      - error")
    print("      - errors")
    print("      - po_id (if created)")
    print("      - cancellation_reason (if cancelled)")
    print()
    print("   3. Share the error details to get specific help")
    print()
    print("   4. Try changing po_type from 'StockTransfer' to 'normal'")
    print("      and see if that works")
    print()
    
    print("=" * 80)
    print("TROUBLESHOOTING COMPLETE")
    print("=" * 80)
    print()
    print("💡 TIP: The most common issue is invalid supplier/warehouse for StockTransfer.")
    print("   For StockTransfer, both source and destination must be valid warehouses.")
    print()

if __name__ == "__main__":
    debug_po_creation()

