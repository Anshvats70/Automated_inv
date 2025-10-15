"""
Test script to verify inventory table structure and data insertion
"""
import sys
from sqlalchemy import text
from db_config import get_engine
from stockone_inventory_sync import StockOneInventorySync

def test_inventory_table_structure():
    """Test if inventory table exists and has correct structure"""
    print("\n" + "="*60)
    print("TEST: Inventory Table Structure")
    print("="*60)
    
    try:
        engine = get_engine()
        with engine.connect() as conn:
            # Check if table exists
            result = conn.execute(text("""
                SELECT COUNT(*) as count 
                FROM information_schema.tables 
                WHERE table_schema = DATABASE() 
                AND table_name = 'inventory'
            """)).fetchone()
            
            if result.count == 0:
                print("❌ Inventory table does not exist")
                return False
            
            print("✅ Inventory table exists")
            
            # Check table structure
            result = conn.execute(text("DESCRIBE inventory")).fetchall()
            print("\nTable structure:")
            for row in result:
                print(f"  - {row.Field}: {row.Type}")
            
            # Check if table is empty
            result = conn.execute(text("SELECT COUNT(*) as count FROM inventory")).fetchone()
            print(f"\nCurrent records in inventory table: {result.count}")
            
            return True
            
    except Exception as e:
        print(f"❌ Error checking table structure: {e}")
        return False

def test_sample_insert():
    """Test inserting sample data into inventory table"""
    print("\n" + "="*60)
    print("TEST: Sample Data Insert")
    print("="*60)
    
    try:
        engine = get_engine()
        with engine.connect() as conn:
            # Insert sample data
            conn.execute(text("""
                INSERT INTO inventory (as_of_ts, store_id, sku_id, on_hand, in_transit, created_at, updated_at)
                VALUES (NOW(), 999, 'test_sku_001', 50, 10, NOW(), NOW())
            """))
            conn.commit()
            print("✅ Sample data inserted successfully")
            
            # Verify insertion
            result = conn.execute(text("""
                SELECT * FROM inventory 
                WHERE store_id = 999 AND sku_id = 'test_sku_001'
            """)).fetchone()
            
            if result:
                print(f"✅ Data verified: store_id={result.store_id}, sku_id={result.sku_id}, on_hand={result.on_hand}")
            else:
                print("❌ Data not found after insertion")
                return False
            
            # Clean up test data
            conn.execute(text("DELETE FROM inventory WHERE store_id = 999"))
            conn.commit()
            print("✅ Test data cleaned up")
            
            return True
            
    except Exception as e:
        print(f"❌ Error with sample insert: {e}")
        return False

def test_inventory_sync_structure():
    """Test the inventory sync with a mock user"""
    print("\n" + "="*60)
    print("TEST: Inventory Sync Structure")
    print("="*60)
    
    try:
        # Check if we can initialize the sync class
        sync = StockOneInventorySync()
        print("✅ StockOneInventorySync initialized")
        
        # Check warehouse code lookup (this will fail if user doesn't exist, which is expected)
        try:
            warehouse_code = sync.get_warehouse_code(999)  # Non-existent user
            if warehouse_code:
                print(f"✅ Warehouse code lookup works: {warehouse_code}")
            else:
                print("✅ Warehouse code lookup works (returns None for non-existent user)")
        except Exception as e:
            print(f"⚠️  Warehouse code lookup failed (expected if user doesn't exist): {e}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error initializing sync: {e}")
        return False

def main():
    """Run all structure tests"""
    print("\n" + "="*60)
    print("Inventory Table Structure Test Suite")
    print("="*60)
    
    # Test 1: Table structure
    structure_ok = test_inventory_table_structure()
    
    # Test 2: Sample insert
    insert_ok = test_sample_insert()
    
    # Test 3: Sync structure
    sync_ok = test_inventory_sync_structure()
    
    # Summary
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    print(f"1. Table Structure: {'✅ PASS' if structure_ok else '❌ FAIL'}")
    print(f"2. Sample Insert: {'✅ PASS' if insert_ok else '❌ FAIL'}")
    print(f"3. Sync Structure: {'✅ PASS' if sync_ok else '❌ FAIL'}")
    
    if structure_ok and insert_ok and sync_ok:
        print("\n🎉 All structure tests passed! Ready for inventory sync.")
        print("\nNext steps:")
        print("1. Run: python test_stockone_sync.py <your_user_id>")
        print("2. Or run: python stockone_inventory_sync.py <your_user_id>")
    else:
        print("\n⚠️  Some tests failed. Please check the errors above.")
    
    print("="*60 + "\n")

if __name__ == "__main__":
    main()
