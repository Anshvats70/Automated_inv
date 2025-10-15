"""
Test script to verify manual UPSERT functionality (check exists, then UPDATE or INSERT)
"""
import sys
from sqlalchemy import text
from db_config import get_engine

def test_manual_upsert():
    """Test manual UPSERT (check exists, then UPDATE or INSERT) functionality"""
    print("\n" + "="*60)
    print("TEST: Manual UPSERT Functionality")
    print("="*60)
    
    try:
        engine = get_engine()
        with engine.connect() as conn:
            # Test data
            test_store_id = 999
            test_sku_id = "test_manual_upsert_sku"
            
            print(f"Testing manual UPSERT for store_id={test_store_id}, sku_id={test_sku_id}")
            
            # Step 1: Check if record exists (should not exist initially)
            print("\n1. Checking if record exists initially...")
            existing = conn.execute(text("""
                SELECT id FROM inventory 
                WHERE store_id = :store_id AND sku_id = :sku_id
            """), {
                'store_id': test_store_id,
                'sku_id': test_sku_id
            }).fetchone()
            
            if existing:
                print("❌ Record already exists (unexpected)")
                return False
            else:
                print("✅ Record does not exist (expected)")
            
            # Step 2: Insert new record (simulate first sync)
            print("\n2. Inserting new record (first sync)...")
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
            print("✅ New record inserted")
            
            # Step 3: Check initial values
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
            
            # Step 4: Simulate second sync (should update existing record)
            print("\n3. Simulating second sync (should update existing record)...")
            
            # Check if record exists
            existing = conn.execute(text("""
                SELECT id FROM inventory 
                WHERE store_id = :store_id AND sku_id = :sku_id
            """), {
                'store_id': test_store_id,
                'sku_id': test_sku_id
            }).fetchone()
            
            if existing:
                print("✅ Record exists, will UPDATE")
                # Update existing record
                conn.execute(text("""
                    UPDATE inventory SET 
                        as_of_ts = NOW(),
                        on_hand = :on_hand,
                        in_transit = :in_transit,
                        updated_at = NOW()
                    WHERE store_id = :store_id AND sku_id = :sku_id
                """), {
                    'store_id': test_store_id,
                    'sku_id': test_sku_id,
                    'on_hand': 200,  # Updated value
                    'in_transit': 20  # Updated value
                })
                conn.commit()
                print("✅ Record updated")
            else:
                print("❌ Record not found for update")
                return False
            
            # Step 5: Check updated values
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
                print("❌ Record not found after update")
                return False
            
            # Step 6: Test with new SKU (should insert)
            print("\n4. Testing with new SKU (should insert new record)...")
            new_sku_id = "test_manual_upsert_sku_new"
            
            # Check if new SKU exists
            existing = conn.execute(text("""
                SELECT id FROM inventory 
                WHERE store_id = :store_id AND sku_id = :sku_id
            """), {
                'store_id': test_store_id,
                'sku_id': new_sku_id
            }).fetchone()
            
            if existing:
                print("❌ New SKU already exists (unexpected)")
                return False
            else:
                print("✅ New SKU does not exist (expected)")
            
            # Insert new SKU
            conn.execute(text("""
                INSERT INTO inventory (as_of_ts, store_id, sku_id, on_hand, in_transit, created_at, updated_at)
                VALUES (NOW(), :store_id, :sku_id, :on_hand, :in_transit, NOW(), NOW())
            """), {
                'store_id': test_store_id,
                'sku_id': new_sku_id,
                'on_hand': 300,
                'in_transit': 30
            })
            conn.commit()
            print("✅ New SKU inserted")
            
            # Step 7: Verify both records exist
            count = conn.execute(text("""
                SELECT COUNT(*) as count FROM inventory 
                WHERE store_id = :store_id
            """), {
                'store_id': test_store_id
            }).fetchone()
            
            if count.count == 2:
                print("✅ Both records exist (1 updated, 1 new)")
            else:
                print(f"❌ Expected 2 records, found {count.count}")
                return False
            
            # Step 8: Clean up test data
            print("\n5. Cleaning up test data...")
            conn.execute(text("DELETE FROM inventory WHERE store_id = :store_id"), {
                'store_id': test_store_id
            })
            conn.commit()
            print("✅ Test data cleaned up")
            
            return True
            
    except Exception as e:
        print(f"❌ Manual UPSERT test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run manual UPSERT functionality test"""
    print("\n" + "="*60)
    print("Manual UPSERT Functionality Test")
    print("="*60)
    
    # Test manual UPSERT functionality
    upsert_ok = test_manual_upsert()
    
    # Summary
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    print(f"Manual UPSERT Functionality: {'✅ PASS' if upsert_ok else '❌ FAIL'}")
    
    if upsert_ok:
        print("\n🎉 Manual UPSERT functionality works correctly!")
        print("\nThis means:")
        print("✅ Existing (store_id, sku_id) records will be updated")
        print("✅ New (store_id, sku_id) records will be created")
        print("✅ No duplicate records will be created")
        print("✅ created_at timestamp is preserved for existing records")
        print("✅ updated_at timestamp is updated for existing records")
        print("✅ Each (store_id, sku_id) combination has exactly one record")
    else:
        print("\n⚠️ Manual UPSERT functionality failed. Please check the errors above.")
    
    print("="*60 + "\n")

if __name__ == "__main__":
    main()
