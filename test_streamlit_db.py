"""
Test script to verify the updated Streamlit app works with database integration.
This script tests the data loading functionality that the Streamlit app uses.
"""
import sys
from dotenv import load_dotenv
from data_loader import load_data
from utils_validation import required_columns, validate_schema, validate_values, coerce_types

# Load environment variables
load_dotenv()


def test_data_loading():
    """Test the data loading functionality used by the Streamlit app."""
    print("=" * 60)
    print("Testing Streamlit App Database Integration")
    print("=" * 60)
    
    try:
        print("\n📊 Loading data from database...")
        sales_df, inventory_df, lead_times_df, sku_master_df = load_data(source="db")
        
        print(f"✅ Data loaded successfully:")
        print(f"   - Sales: {len(sales_df)} rows")
        print(f"   - Inventory: {len(inventory_df)} rows")
        print(f"   - Lead Times: {len(lead_times_df)} rows")
        print(f"   - SKU Master: {len(sku_master_df)} rows")
        
        return sales_df, inventory_df, lead_times_df, sku_master_df
        
    except Exception as e:
        print(f"❌ Error loading data: {e}")
        return None, None, None, None


def test_validation(sales_df, inventory_df, lead_times_df, sku_master_df):
    """Test the validation functionality used by the Streamlit app."""
    print("\n" + "=" * 60)
    print("Testing Data Validation")
    print("=" * 60)
    
    req_cols = required_columns()
    data_dict = {
        "sales.csv": sales_df,
        "inventory.csv": inventory_df,
        "lead_times.csv": lead_times_df,
        "sku_master.csv": sku_master_df,
    }
    
    results = {}
    
    for name, df in data_dict.items():
        if df is None or df.empty:
            print(f"❌ {name}: No data to validate")
            results[name] = False
            continue
            
        try:
            print(f"\n🔍 Validating {name}...")
            
            # Test schema validation
            validate_schema(df, req_cols[name], name)
            print(f"   ✅ Schema validation passed")
            
            # Test type coercion
            df_coerced = coerce_types(df, name)
            print(f"   ✅ Type coercion passed")
            
            # Test value validation
            validate_values(df_coerced, name)
            print(f"   ✅ Value validation passed")
            
            results[name] = True
            
        except Exception as e:
            print(f"   ❌ Validation failed: {e}")
            results[name] = False
    
    return results


def main():
    print("\n" + "=" * 60)
    print("STREAMLIT APP DATABASE INTEGRATION TEST")
    print("=" * 60)
    
    # Test data loading
    sales_df, inventory_df, lead_times_df, sku_master_df = test_data_loading()
    
    if sales_df is None:
        print("\n❌ Data loading failed. Cannot proceed with validation tests.")
        return 1
    
    # Test validation
    results = test_validation(sales_df, inventory_df, lead_times_df, sku_master_df)
    
    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    
    all_passed = all(results.values())
    for name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{status}: {name}")
    
    if all_passed:
        print("\n🎉 All tests passed! Streamlit app should work correctly with database.")
        print("\nTo run the Streamlit app:")
        print("   streamlit run app_upload_only.py")
        return 0
    else:
        print("\n⚠️  Some tests failed. Check the errors above before running the Streamlit app.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
