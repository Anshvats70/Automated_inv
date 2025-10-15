"""
Test sales data validation in the Streamlit app.
"""
import pandas as pd
from dotenv import load_dotenv
from db_config import get_engine
from db_queries import load_sales
from utils_validation import validate_schema, validate_values, coerce_types, required_columns

# Load environment variables
load_dotenv()


def test_sales_validation():
    """Test sales data validation."""
    print("=" * 60)
    print("SALES VALIDATION TEST")
    print("=" * 60)
    
    try:
        engine = get_engine()
        
        print("\n1. Loading sales data...")
        sales_df = load_sales(engine, limit=10)
        print(f"✅ Loaded {len(sales_df)} rows")
        print(f"Columns: {list(sales_df.columns)}")
        
        print("\n2. Raw data types:")
        print(sales_df.dtypes)
        
        print("\n3. Sample raw data:")
        print(sales_df.head(3))
        
        print("\n4. Testing schema validation...")
        req_cols = required_columns()
        validate_schema(sales_df, req_cols["sales.csv"], "sales.csv")
        print("✅ Schema validation passed")
        
        print("\n5. Testing type coercion...")
        try:
            sales_coerced = coerce_types(sales_df, "sales.csv")
            print("✅ Type coercion passed")
            print("Coerced data types:")
            print(sales_coerced.dtypes)
            print("\nSample coerced data:")
            print(sales_coerced.head(3))
            
            print("\n6. Testing value validation...")
            validate_values(sales_coerced, "sales.csv")
            print("✅ Value validation passed")
            
            print(f"\n✅ All validations passed! Sales data should work in Streamlit app.")
            return True
            
        except Exception as e:
            print(f"❌ Validation failed: {e}")
            print(f"Error type: {type(e)}")
            
            # Check specific date parsing issues
            print("\n7. Checking date parsing...")
            try:
                test_dates = pd.to_datetime(sales_df["sales_date"], errors="coerce")
                print(f"Date parsing result: {test_dates.dtype}")
                print(f"Parsed dates: {test_dates.head()}")
                print(f"Any NaT values: {test_dates.isna().any()}")
                if test_dates.isna().any():
                    print(f"Failed to parse dates: {sales_df[sales_df['sales_date'].isin(sales_df[test_dates.isna()]['sales_date'])]['sales_date'].unique()}")
            except Exception as date_e:
                print(f"Date parsing error: {date_e}")
            
            return False
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return False


if __name__ == "__main__":
    success = test_sales_validation()
    print(f"\n{'✅ SUCCESS' if success else '❌ FAILED'}")



