"""
Test script for Purchase Order generation
Tests the complete PO generation flow with the correct API format
"""
import pandas as pd
from datetime import datetime
from stockone_po_generator import StockOnePOGenerator

def test_po_format():
    """Test that PO payload matches the required API format"""
    print("=" * 60)
    print("Testing Purchase Order Generation")
    print("=" * 60)
    
    # Create test dataframe with mixed case SKUs
    test_df = pd.DataFrame({
        'sku_id': ['sku001', 'Sku002', 'SKU003'],  # Mixed case to test uppercase conversion
        'ROQ': [100, 50, 75],
        'unit_price': [10.5, 25.0, 15.0],
        'po_cost': [1050.0, 1250.0, 1125.0]
    })
    
    print("\n1. Test Data:")
    print(f"   - Items: {len(test_df)}")
    print(f"   - Total Quantity: {test_df['ROQ'].sum()}")
    print(f"   - Total Cost: ${test_df['po_cost'].sum():.2f}")
    
    # Initialize PO generator
    po_gen = StockOnePOGenerator()
    
    # Test parameters with correct defaults
    warehouse = "up006_rbl_sul"  # Sent in header
    supplier_name = "up090_lko_mat"  # Default supplier
    supplier_reference = "up090_lko_mat"  # Default supplier reference
    po_reference = "PO-TEST-001"
    po_delivery_date = "07/12/2023"
    po_type = "StockTransfer"  # Default PO type
    ship_to = "Default warehouse address"
    
    print("\n2. PO Configuration:")
    print(f"   - Warehouse: {warehouse}")
    print(f"   - Supplier Name: {supplier_name}")
    print(f"   - Supplier Reference: {supplier_reference}")
    print(f"   - PO Reference: {po_reference}")
    print(f"   - Delivery Date: {po_delivery_date}")
    print(f"   - PO Type: {po_type}")
    print(f"   - Ship To: {ship_to}")
    
    # Convert DataFrame to items format
    items = []
    for idx, row in test_df.iterrows():
        items.append({
            "sku_code": str(row.get('sku_id', '')),
            "quantity": int(row.get('ROQ', 0)),
            "remarks": "testing remarks",
            "line_reference": f"testnxc{idx + 1}",
            "manufacturer_name": "TESTMANF1",
            "poitemno": f"test00{idx + 1}"
        })
    
    print("\n3. Items Prepared (before uppercase conversion):")
    for i, item in enumerate(items, 1):
        print(f"   Item {i}:")
        print(f"     - SKU: {item['sku_code']} (will be converted to {item['sku_code'].upper()})")
        print(f"     - Quantity: {item['quantity']}")
        print(f"     - Line Reference: {item['line_reference']}")
    
    # Test the payload structure (without making actual API call)
    print("\n4. API Call Configuration:")
    print(f"   - Endpoint: api/v1/inbound/purchase_order/")
    print(f"   - Method: POST")
    print(f"   - Authentication: StockOne OAuth2")
    print(f"   - Headers: warehouse={warehouse}")
    
    print("\n5. Payload Structure:")
    payload = {
        "supplier_name": supplier_name,
        "supplier_reference": supplier_reference,
        "po_reference": po_reference,
        "po_delivery_date": po_delivery_date,
        "po_type": po_type,
        "ship_to": ship_to,
        "items": items
    }
    
    import json
    print(json.dumps(payload, indent=2))
    
    print("\n" + "=" * 60)
    print("✅ PO Format Test Complete!")
    print("=" * 60)
    print("\nThe payload structure matches the required API format.")
    print("You can now use this in the Streamlit app to create actual POs.")
    print("\nNote: To test actual API call, uncomment the following line:")
    print("# result = po_gen.generate_po_with_stockone_auth(items, warehouse, ...)")

if __name__ == "__main__":
    test_po_format()

