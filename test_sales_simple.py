"""
Simple test to check sales data loading.
"""
import pandas as pd
from dotenv import load_dotenv
from db_config import get_engine
from db_queries import load_sales

# Load environment variables
load_dotenv()


def test_sales_loading():
    """Test sales data loading."""
    print("=" * 60)
    print("SIMPLE SALES LOADING TEST")
    print("=" * 60)
    
    try:
        engine = get_engine()
        
        print("\n1. Testing load_sales function...")
        sales_df = load_sales(engine, limit=10)
        
        print(f"✅ load_sales returned {len(sales_df)} rows")
        print(f"Columns: {list(sales_df.columns)}")
        
        if len(sales_df) > 0:
            print("\nFirst 3 rows:")
            print(sales_df.head(3))
            
            print(f"\nData types:")
            print(sales_df.dtypes)
            
            print(f"\nSample values:")
            print(f"store_id values: {sales_df['store_id'].unique()[:5]}")
            print(f"sku_id values: {sales_df['sku_id'].unique()[:5]}")
            print(f"sales_date range: {sales_df['sales_date'].min()} to {sales_df['sales_date'].max()}")
            
        else:
            print("❌ No sales data loaded!")
            
            # Try direct query
            print("\n2. Testing direct query...")
            from sqlalchemy import text
            with engine.connect() as conn:
                result = conn.execute(text("SELECT COUNT(*) FROM sales"))
                count = result.fetchone()[0]
                print(f"Direct count query: {count} rows")
                
                if count > 0:
                    result = conn.execute(text("SELECT * FROM sales LIMIT 3"))
                    rows = result.fetchall()
                    print(f"Direct query returned {len(rows)} rows")
                    for i, row in enumerate(rows):
                        print(f"  Row {i+1}: {row}")
        
        return len(sales_df) > 0
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return False


if __name__ == "__main__":
    success = test_sales_loading()
    print(f"\n{'✅ SUCCESS' if success else '❌ FAILED'}")


