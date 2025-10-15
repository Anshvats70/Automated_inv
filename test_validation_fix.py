"""
Test script to verify that the validation fixes work with missing values.
"""
import pandas as pd
import numpy as np
from utils_validation import validate_schema, validate_values, coerce_types, required_columns


def test_missing_values():
    """Test validation with missing values."""
    print("=" * 60)
    print("Testing Validation with Missing Values")
    print("=" * 60)
    
    # Create test data with missing values
    sales_data = {
        'sales_date': ['2024-01-01', '2024-01-02', '2024-01-03'],
        'store_id': [1, 2, None],  # Missing value
        'sku_id': [101, 102, 103],
        'qty': [10, 20, None],  # Missing value
        'price': [5.99, 7.50, 9.99],
        'promo_flag': [0, 1, None]  # Missing value
    }
    
    inventory_data = {
        'as_of_ts': ['2024-01-01', '2024-01-02', '2024-01-03'],
        'store_id': [1, 2, 3],
        'sku_id': [101, None, 103],  # Missing value
        'on_hand': [50, 60, None],  # Missing value
        'in_transit': [10, 20, 30]
    }
    
    lead_times_data = {
        'supplier_id': [None, 'SUP002', 'SUP003'],  # Missing value
        'sku_id': [101, 102, 103],
        'lead_time_days': [7, None, 5],  # Missing value
        'lead_time_std': [1.0, 1.5, 2.0]
    }
    
    sku_master_data = {
        'sku_id': [101, None, 103],  # Missing value
        'category': ['Beverages', 'Food', 'Snacks'],
        'brand': ['BrandA', 'BrandB', 'BrandC'],
        'case_pack': [6, 12, None],  # Missing value
        'shelf_life_days': [365, 180, 90],
        'moq': [0, 10, 5],
        'perishable_flag': [0, 1, None]  # Missing value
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
        print(f"   Original data shape: {df.shape}")
        print(f"   Missing values: {df.isnull().sum().sum()}")
        
        try:
            # Test schema validation
            req_cols = required_columns()
            validate_schema(df, req_cols[name], name)
            print("   ✅ Schema validation passed")
            
            # Test type coercion
            df_coerced = coerce_types(df, name)
            print("   ✅ Type coercion passed")
            print(f"   Coerced data shape: {df_coerced.shape}")
            
            # Test value validation
            validate_values(df_coerced, name)
            print("   ✅ Value validation passed")
            
            results[name] = True
            
        except Exception as e:
            print(f"   ❌ Validation failed: {e}")
            results[name] = False
    
    return results


def main():
    print("\n" + "=" * 60)
    print("VALIDATION FIX TEST")
    print("=" * 60)
    
    results = test_missing_values()
    
    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    
    all_passed = all(results.values())
    for name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{status}: {name}")
    
    if all_passed:
        print("\n🎉 All validation tests passed! Missing values are handled correctly.")
        return 0
    else:
        print("\n⚠️  Some validation tests failed. Check the errors above.")
        return 1


if __name__ == "__main__":
    import sys
    sys.exit(main())
