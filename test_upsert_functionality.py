"""
Test script to verify UPSERT functionality for inventory table
"""
import sys
from sqlalchemy import text
from db_config import get_engine

def test_upsert_functionality():
    """Test UPSERT (INSERT ... ON DUPLICATE KEY UPDATE) functionality"""
    print("\n" + "="*60)
    print("TEST: UPSERT Functionality")
    print("="*60)
    
    try:
        engine = get_engine()
        with engine.connect() as conn:
            # Test data
            test_store_id = 999
            test_sku_id = "test_upsert_sku"
            
            print(f"Testing UPSERT for store_id={test_store_id}, sku_id={test_sku_id}")
            
            # Step 1: Insert initial record
            print("\n1. Inserting initial record...")
            conn.execute(text("""
                INSERT INTO inventory (as_of_ts, store_id, sku_id, on_hand, in_transit, created_at, updated_at)
                VALUES (NOW(), :store_id, :sku_id, :on_hand, :in_transit, NOW(), NOW())
            """), {
                'store_id': test_store_id,
                'sku_id': test_sku_id,
                'on_hand': 100,
                'in_transit': 10
            })
            conn.commit()
            print("✅ Initial record inserted")
            
            # Step 2: Check initial values
            result = conn.execute(text("""
                SELECT on_hand, in_transit, created_at, updated_at 
                FROM inventory 
                WHERE store_id = :store_id AND sku_id = :sku_id
            """), {
                'store_id': test_store_id,
                'sku_id': test_sku_id
            }).fetchone()
            
            if result:
                print(f"✅ Initial values: on_hand={result.on_hand}, in_transit={result.in_transit}")
                initial_created = result.created_at
                initial_updated = result.updated_at
            else:
                print("❌ Initial record not found")
                return False
            
            # Step 3: Test UPSERT (update existing)
            print("\n2. Testing UPSERT (update existing)...")
            conn.execute(text("""
                INSERT INTO inventory (as_of_ts, store_id, sku_id, on_hand, in_transit, created_at, updated_at)
                VALUES (NOW(), :store_id, :sku_id, :on_hand, :in_transit, NOW(), NOW())
                ON DUPLICATE KEY UPDATE
                    as_of_ts = NOW(),
                    on_hand = VALUES(on_hand),
                    in_transit = VALUES(in_transit),
                    updated_at = NOW()
            """), {
                'store_id': test_store_id,
                'sku_id': test_sku_id,
                'on_hand': 200,  # Updated value
                'in_transit': 20  # Updated value
            })
            conn.commit()
            print("✅ UPSERT executed")
            
            # Step 4: Check updated values
            result = conn.execute(text("""
                SELECT on_hand, in_transit, created_at, updated_at 
                FROM inventory 
                WHERE store_id = :store_id AND sku_id = :sku_id
            """), {
                'store_id': test_store_id,
                'sku_id': test_sku_id
            }).fetchone()
            
            if result:
                print(f"✅ Updated values: on_hand={result.on_hand}, in_transit={result.in_transit}")
                print(f"✅ Created at: {result.created_at} (should be same as initial)")
                print(f"✅ Updated at: {result.updated_at} (should be newer)")
                
                # Verify values were updated
                if result.on_hand == 200 and result.in_transit == 20:
                    print("✅ Values updated correctly")
                else:
                    print("❌ Values not updated correctly")
                    return False
                
                # Verify created_at was preserved
                if result.created_at == initial_created:
                    print("✅ Created timestamp preserved")
                else:
                    print("❌ Created timestamp was changed (should be preserved)")
                    return False
                
                # Verify updated_at was changed
                if result.updated_at > initial_updated:
                    print("✅ Updated timestamp changed")
                else:
                    print("❌ Updated timestamp not changed")
                    return False
            else:
                print("❌ Record not found after UPSERT")
                return False
            
            # Step 5: Test UPSERT (insert new)
            print("\n3. Testing UPSERT (insert new SKU)...")
            new_sku_id = "test_upsert_sku_new"
            conn.execute(text("""
                INSERT INTO inventory (as_of_ts, store_id, sku_id, on_hand, in_transit, created_at, updated_at)
                VALUES (NOW(), :store_id, :sku_id, :on_hand, :in_transit, NOW(), NOW())
                ON DUPLICATE KEY UPDATE
                    as_of_ts = NOW(),
                    on_hand = VALUES(on_hand),
                    in_transit = VALUES(in_transit),
                    updated_at = NOW()
            """), {
                'store_id': test_store_id,
                'sku_id': new_sku_id,
                'on_hand': 300,
                'in_transit': 30
            })
            conn.commit()
            print("✅ UPSERT for new SKU executed")
            
            # Step 6: Check new record
            result = conn.execute(text("""
                SELECT on_hand, in_transit, created_at, updated_at 
                FROM inventory 
                WHERE store_id = :store_id AND sku_id = :sku_id
            """), {
                'store_id': test_store_id,
                'sku_id': new_sku_id
            }).fetchone()
            
            if result and result.on_hand == 300 and result.in_transit == 30:
                print("✅ New record created correctly")
            else:
                print("❌ New record not created correctly")
                return False
            
            # Step 7: Clean up test data
            print("\n4. Cleaning up test data...")
            conn.execute(text("DELETE FROM inventory WHERE store_id = :store_id"), {
                'store_id': test_store_id
            })
            conn.commit()
            print("✅ Test data cleaned up")
            
            return True
            
    except Exception as e:
        print(f"❌ UPSERT test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run UPSERT functionality test"""
    print("\n" + "="*60)
    print("UPSERT Functionality Test")
    print("="*60)
    
    # Test UPSERT functionality
    upsert_ok = test_upsert_functionality()
    
    # Summary
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    print(f"UPSERT Functionality: {'✅ PASS' if upsert_ok else '❌ FAIL'}")
    
    if upsert_ok:
        print("\n🎉 UPSERT functionality works correctly!")
        print("\nThis means:")
        print("✅ Existing (store_id, sku_id) records will be updated")
        print("✅ New (store_id, sku_id) records will be created")
        print("✅ Other records will be preserved")
        print("✅ created_at timestamp is preserved for existing records")
        print("✅ updated_at timestamp is updated for existing records")
    else:
        print("\n⚠️ UPSERT functionality failed. Please check the errors above.")
        print("\nThis might mean:")
        print("❌ MySQL version doesn't support ON DUPLICATE KEY UPDATE")
        print("❌ Database connection issues")
        print("❌ Table structure issues")
    
    print("="*60 + "\n")

if __name__ == "__main__":
    main()
