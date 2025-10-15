"""
Test script for StockOne inventory synchronization
"""
import sys
import logging
from stockone_auth import StockOneClient
from stockone_inventory_sync import StockOneInventorySync

# Setup detailed logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)


def test_authentication():
    """Test StockOne authentication"""
    print("\n" + "="*60)
    print("TEST 1: StockOne Authentication")
    print("="*60)
    
    try:
        client = StockOneClient()
        print(f"✅ Authentication successful")
        print(f"   Access token: {client._access_token[:30]}...")
        print(f"   Token expires at: {client._token_expires_at}")
        return True
    except Exception as e:
        print(f"❌ Authentication failed: {e}")
        return False


def test_api_call(warehouse_code: str):
    """Test API call to StockOne"""
    print("\n" + "="*60)
    print("TEST 2: StockOne API Call")
    print("="*60)
    
    try:
        client = StockOneClient()
        response = client.call_api(
            method='GET',
            endpoint='api/v1/inventory/inventory_callback/',
            params={
                'zone_type': 'Sellable',
                'pagenum': 1,
                'limit': 5
            },
            headers={
                'warehouse': warehouse_code
            }
        )
        
        items = response.get('data', [])
        print(f"✅ API call successful")
        print(f"   Retrieved {len(items)} items")
        
        if items:
            print(f"   Sample item:")
            sample = items[0]
            print(f"     - SKU: {sample.get('sku_code')}")
            print(f"     - Available: {sample.get('available_quantity')}")
            print(f"     - Cycle Stock: {sample.get('cycle_stock_quantity')}")
            print(f"     - Open Orders: {sample.get('open_order_quantity')}")
        
        return True
    except Exception as e:
        print(f"❌ API call failed: {e}")
        return False


def test_warehouse_lookup(user_id: int):
    """Test warehouse code lookup"""
    print("\n" + "="*60)
    print("TEST 3: Warehouse Code Lookup")
    print("="*60)
    
    try:
        sync = StockOneInventorySync()
        warehouse_code = sync.get_warehouse_code(user_id)
        
        if warehouse_code:
            print(f"✅ Warehouse code found")
            print(f"   User ID: {user_id}")
            print(f"   Warehouse Code: {warehouse_code}")
            return warehouse_code
        else:
            print(f"❌ No warehouse code found for user_id: {user_id}")
            print(f"   Please check the shorting_hubs table")
            return None
    except Exception as e:
        print(f"❌ Warehouse lookup failed: {e}")
        return None


def test_full_sync(user_id: int):
    """Test full inventory synchronization"""
    print("\n" + "="*60)
    print("TEST 4: Full Inventory Synchronization")
    print("="*60)
    print(f"   User ID: {user_id}")
    print(f"   Starting sync...")
    
    try:
        sync = StockOneInventorySync()
        sync.get_inventory(user_id)
        print(f"✅ Inventory sync completed successfully")
        return True
    except Exception as e:
        print(f"❌ Inventory sync failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all tests"""
    print("\n" + "="*60)
    print("StockOne Integration Test Suite")
    print("="*60)
    
    if len(sys.argv) < 2:
        print("\nUsage: python test_stockone_sync.py <user_id>")
        print("Example: python test_stockone_sync.py 123")
        sys.exit(1)
    
    user_id = int(sys.argv[1])
    
    # Test 1: Authentication
    auth_success = test_authentication()
    if not auth_success:
        print("\n⚠️  Authentication failed. Cannot continue with other tests.")
        sys.exit(1)
    
    # Test 2: Warehouse lookup
    warehouse_code = test_warehouse_lookup(user_id)
    if not warehouse_code:
        print("\n⚠️  Warehouse code not found. Cannot test API calls.")
        print("   Please ensure the user exists in shorting_hubs table")
        sys.exit(1)
    
    # Test 3: API call
    api_success = test_api_call(warehouse_code)
    if not api_success:
        print("\n⚠️  API call failed. Check warehouse code and permissions.")
        sys.exit(1)
    
    # Test 4: Full sync
    sync_success = test_full_sync(user_id)
    
    # Summary
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    print(f"1. Authentication: {'✅ PASS' if auth_success else '❌ FAIL'}")
    print(f"2. Warehouse Lookup: {'✅ PASS' if warehouse_code else '❌ FAIL'}")
    print(f"3. API Call: {'✅ PASS' if api_success else '❌ FAIL'}")
    print(f"4. Full Sync: {'✅ PASS' if sync_success else '❌ FAIL'}")
    
    if auth_success and warehouse_code and api_success and sync_success:
        print("\n🎉 All tests passed! StockOne integration is working correctly.")
    else:
        print("\n⚠️  Some tests failed. Please review the errors above.")
    
    print("="*60 + "\n")


if __name__ == "__main__":
    main()

