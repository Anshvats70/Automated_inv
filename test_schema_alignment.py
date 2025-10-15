"""
Test script to verify that the schema alignment fixes work with the actual database structure.
"""
import pandas as pd
import numpy as np
from utils_validation import validate_schema, validate_values, coerce_types, required_columns


def test_schema_alignment():
    """Test validation with database-like data structure."""
    print("=" * 60)
    print("Testing Schema Alignment with Database Structure")
    print("=" * 60)
    
    # Create test data matching your actual database schema
    sales_data = {
        'sales_date': ['2024-01-01', '2024-01-02', '2024-01-03'],
        'store_id': ['store_001', 'store_002', 'store_003'],  # VARCHAR(20) - string
        'sku_id': ['sku_101', 'sku_102', 'sku_103'],  # VARCHAR(20) - string
        'qty': [10, 20, 30],
        'price': [5.99, 7.50, 9.99],
        'promo_flag': [0, 1, 0]
    }
    
    inventory_data = {
        'as_of_ts': ['2024-01-01 10:00:00', '2024-01-02 10:00:00', '2024-01-03 10:00:00'],
        'store_id': ['store_001', 'store_002', 'store_003'],  # VARCHAR(20) - string
        'sku_id': ['sku_101', 'sku_102', 'sku_103'],  # VARCHAR(20) - string
        'on_hand': [50, 60, 40],
        'in_transit': [10, 20, 15]
    }
    
    lead_times_data = {
        'supplier_id': ['supplier_001', 'supplier_002', 'supplier_003'],  # VARCHAR(20) - string
        'sku_id': ['sku_101', 'sku_102', 'sku_103'],  # VARCHAR(20) - string
        'lead_time_days': [7, 5, 10],
        'lead_time_std': [1.0, 1.5, 2.0]
    }
    
    sku_master_data = {
        'sku_id': ['sku_101', 'sku_102', 'sku_103'],  # VARCHAR(20) - string
        'category': ['Beverages', 'Food', 'Snacks'],
        'brand': ['BrandA', 'BrandB', 'BrandC'],
        'case_pack': [6, 12, 24],
        'shelf_life_days': [365, 180, 90],
        'moq': [0, 10, 5],
        'perishable_flag': [0, 1, 1]
    }
    
    test_cases = [
        ("sales.csv", pd.DataFrame(sales_data)),
        ("inventory.csv", pd.DataFrame(inventory_data)),
        ("lead_times.csv", pd.DataFrame(lead_times_data)),
        ("sku_master.csv", pd.DataFrame(sku_master_data))
    ]
    
    results = {}
    
    for name, df in test_cases:
        print(f"\n🔍 Testing {name}...")
        print(f"   Data shape: {df.shape}")
        print(f"   Column types:")
        for col, dtype in df.dtypes.items():
            print(f"     {col}: {dtype}")
        
        try:
            # Test schema validation
            req_cols = required_columns()
            validate_schema(df, req_cols[name], name)
            print("   ✅ Schema validation passed")
            
            # Test type coercion
            df_coerced = coerce_types(df, name)
            print("   ✅ Type coercion passed")
            print(f"   Coerced column types:")
            for col, dtype in df_coerced.dtypes.items():
                print(f"     {col}: {dtype}")
            
            # Test value validation
            validate_values(df_coerced, name)
            print("   ✅ Value validation passed")
            
            # Verify string IDs are preserved
            if name == "sales.csv":
                assert df_coerced["store_id"].dtype == 'object', "store_id should remain string"
                assert df_coerced["sku_id"].dtype == 'object', "sku_id should remain string"
                print("   ✅ String IDs preserved correctly")
            elif name == "inventory.csv":
                assert df_coerced["store_id"].dtype == 'object', "store_id should remain string"
                assert df_coerced["sku_id"].dtype == 'object', "sku_id should remain string"
                print("   ✅ String IDs preserved correctly")
            elif name == "lead_times.csv":
                assert df_coerced["supplier_id"].dtype == 'object', "supplier_id should remain string"
                assert df_coerced["sku_id"].dtype == 'object', "sku_id should remain string"
                print("   ✅ String IDs preserved correctly")
            elif name == "sku_master.csv":
                assert df_coerced["sku_id"].dtype == 'object', "sku_id should remain string"
                print("   ✅ String ID preserved correctly")
            
            results[name] = True
            
        except Exception as e:
            print(f"   ❌ Validation failed: {e}")
            results[name] = False
    
    return results


def main():
    print("\n" + "=" * 60)
    print("SCHEMA ALIGNMENT TEST")
    print("=" * 60)
    
    results = test_schema_alignment()
    
    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    
    all_passed = all(results.values())
    for name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{status}: {name}")
    
    if all_passed:
        print("\n🎉 All schema alignment tests passed!")
        print("✅ String IDs (store_id, sku_id, supplier_id) are preserved as strings")
        print("✅ Numeric columns are properly validated")
        print("✅ Database schema alignment is correct")
        return 0
    else:
        print("\n⚠️  Some schema alignment tests failed. Check the errors above.")
        return 1


if __name__ == "__main__":
    import sys
    sys.exit(main())
