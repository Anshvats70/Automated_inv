"""
Generate cURL command for Purchase Order creation
This script generates a ready-to-use curl command with actual auth token
"""
from stockone_auth import StockOneClient
import json

def generate_curl_command():
    """Generate complete curl command with auth token"""
    
    # Get authentication token
    client = StockOneClient()
    token = client._access_token
    
    # Example payload
    payload = {
        "supplier_name": "up090_lko_mat",
        "supplier_reference": "up090_lko_mat",
        "po_reference": "PO-2025-001",
        "po_delivery_date": "15/10/2025",
        "po_type": "StockTransfer",
        "ship_to": "Warehouse Address, City, State",
        "items": [
            {
                "sku": "SKU001",
                "order_quantity": "100",
                "measurement_unit": "UNITS",
                "remarks": "Replenishment order",
                "aux_data": {
                    "line_reference": "line_1",
                    "manufacturer_name": "",
                    "poitemno": "item_1"
                }
            },
            {
                "sku": "SKU002",
                "order_quantity": "50",
                "measurement_unit": "UNITS",
                "remarks": "Replenishment order",
                "aux_data": {
                    "line_reference": "line_2",
                    "manufacturer_name": "",
                    "poitemno": "item_2"
                }
            }
        ]
    }
    
    # Generate curl command
    curl_command = f"""curl --location 'https://rzn1-be.stockone.com/api/v1/inbound/purchase_order/' \\
--header 'Authorization: {token}' \\
--header 'warehouse: up006_rbl_sul' \\
--header 'Content-Type: application/json' \\
--data '{json.dumps(payload, indent=2)}'"""
    
    return curl_command, token, payload


if __name__ == "__main__":
    print("=" * 80)
    print("PURCHASE ORDER - cURL COMMAND GENERATOR")
    print("=" * 80)
    print()
    
    curl_cmd, token, payload = generate_curl_command()
    
    print("📋 CONFIGURATION:")
    print(f"   Supplier: up090_lko_mat")
    print(f"   Warehouse: up006_rbl_sul")
    print(f"   Endpoint: /api/v1/inbound/purchase_order/")
    print()
    
    print("🔐 AUTHENTICATION TOKEN:")
    print(f"   {token[:50]}...")
    print()
    
    print("📦 PAYLOAD:")
    print(json.dumps(payload, indent=2))
    print()
    
    print("=" * 80)
    print("💻 COMPLETE cURL COMMAND:")
    print("=" * 80)
    print()
    print(curl_cmd)
    print()
    
    # Save to file
    with open("po_curl_command.txt", "w") as f:
        f.write("# Purchase Order API - cURL Command\n")
        f.write("# Generated with actual OAuth2 token\n")
        f.write("# Token expires in ~10 hours\n\n")
        f.write(curl_cmd)
    
    print("=" * 80)
    print("✅ cURL command saved to: po_curl_command.txt")
    print("=" * 80)
    print()
    print("📝 NOTES:")
    print("   - Token is valid for ~10 hours")
    print("   - Replace SKU codes and quantities with your actual data")
    print("   - Change po_reference and po_delivery_date as needed")
    print("   - For stock transfer, set po_type to 'StockTransfer'")
    print()

