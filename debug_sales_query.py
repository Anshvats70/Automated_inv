"""
Debug script to check sales table data and query.
"""
import sys
from dotenv import load_dotenv
from db_config import get_engine
from db_queries import load_sales
from sqlalchemy import text

# Load environment variables
load_dotenv()


def debug_sales_table():
    """Debug sales table data and queries."""
    print("=" * 60)
    print("DEBUGGING SALES TABLE")
    print("=" * 60)
    
    try:
        engine = get_engine()
        
        with engine.connect() as conn:
            # Check if sales table exists and has data
            print("\n1. Checking sales table structure...")
            result = conn.execute(text("SHOW TABLES LIKE 'sales'"))
            tables = result.fetchall()
            if not tables:
                print("❌ Sales table does not exist!")
                return False
            print("✅ Sales table exists")
            
            # Check table structure
            print("\n2. Checking sales table structure...")
            result = conn.execute(text("DESCRIBE sales"))
            columns = result.fetchall()
            print("Columns:")
            for col in columns:
                print(f"  - {col[0]}: {col[1]} {'NULL' if col[2] == 'YES' else 'NOT NULL'}")
            
            # Check row count
            print("\n3. Checking row count...")
            result = conn.execute(text("SELECT COUNT(*) FROM sales"))
            count = result.fetchone()[0]
            print(f"Total rows in sales table: {count}")
            
            if count == 0:
                print("❌ Sales table is empty!")
                return False
            
            # Show sample data
            print("\n4. Sample data from sales table...")
            result = conn.execute(text("SELECT * FROM sales LIMIT 5"))
            rows = result.fetchall()
            if rows:
                # Get column names from the result keys
                if hasattr(result, 'keys'):
                    column_names = result.keys()
                else:
                    # Fallback: use the columns from the query
                    column_names = ['id', 'sales_date', 'store_id', 'sku_id', 'qty', 'price', 'promo_flag']
                print("Columns:", list(column_names))
                print("Sample rows:")
                for i, row in enumerate(rows):
                    print(f"  Row {i+1}: {dict(zip(column_names, row))}")
            else:
                print("❌ No data found in sales table!")
                return False
            
            # Test our load_sales function
            print("\n5. Testing load_sales function...")
            try:
                sales_df = load_sales(engine, limit=10)
                print(f"✅ load_sales returned {len(sales_df)} rows")
                if len(sales_df) > 0:
                    print("Columns:", list(sales_df.columns))
                    print("Sample data:")
                    print(sales_df.head())
                else:
                    print("❌ load_sales returned 0 rows!")
                    
                    # Try a direct query to debug
                    print("\n6. Testing direct query...")
                    direct_query = """
                    SELECT sales_date, store_id, sku_id, qty, price, promo_flag
                    FROM sales
                    LIMIT 5
                    """
                    result = conn.execute(text(direct_query))
                    rows = result.fetchall()
                    if rows:
                        print("✅ Direct query works, returned", len(rows), "rows")
                        for i, row in enumerate(rows):
                            print(f"  Row {i+1}: {row}")
                    else:
                        print("❌ Direct query also returns 0 rows!")
                        
            except Exception as e:
                print(f"❌ load_sales function failed: {e}")
                
                # Try a simpler query
                print("\n6. Testing simple query...")
                try:
                    result = conn.execute(text("SELECT * FROM sales LIMIT 1"))
                    row = result.fetchone()
                    if row:
                        print("✅ Simple query works")
                        print("Row:", row)
                    else:
                        print("❌ Simple query returns no data")
                except Exception as e2:
                    print(f"❌ Simple query failed: {e2}")
        
        return True
        
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        return False


def main():
    print("\n" + "=" * 60)
    print("SALES TABLE DEBUG SCRIPT")
    print("=" * 60)
    
    success = debug_sales_table()
    
    if success:
        print("\n✅ Debug completed successfully")
    else:
        print("\n❌ Debug found issues with sales table")
    
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
