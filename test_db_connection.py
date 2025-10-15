"""
Test script to verify database connection and data loading.
This script tests:
1. Database connection
2. Loading data from each table
3. Verifying data structure
"""
import sys
from dotenv import load_dotenv
from db_config import get_engine
from db_queries import load_sales, load_inventory, load_lead_times, load_sku_master

# Load environment variables
load_dotenv()


def test_connection():
    """Test database connection."""
    print("=" * 60)
    print("Testing database connection...")
    print("=" * 60)
    
    try:
        from sqlalchemy import text
        engine = get_engine()
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1 as test"))
            row = result.fetchone()
            if row and row[0] == 1:
                print("✅ Database connection successful!")
                return engine
            else:
                print("❌ Database connection failed!")
                return None
    except Exception as e:
        print(f"❌ Database connection error: {e}")
        return None


def test_table_loading(engine):
    """Test loading data from each table."""
    print("\n" + "=" * 60)
    print("Testing table data loading...")
    print("=" * 60)
    
    results = {}
    
    # Test sales table
    try:
        print("\n📊 Loading sales table...")
        sales_df = load_sales(engine, limit=10)
        print(f"✅ Sales table loaded: {len(sales_df)} rows")
        print(f"   Columns: {', '.join(sales_df.columns.tolist())}")
        if len(sales_df) > 0:
            print(f"   Sample row: {sales_df.iloc[0].to_dict()}")
        results['sales'] = True
    except Exception as e:
        print(f"❌ Error loading sales table: {e}")
        results['sales'] = False
    
    # Test inventory table
    try:
        print("\n📦 Loading inventory table...")
        inventory_df = load_inventory(engine, limit=10)
        print(f"✅ Inventory table loaded: {len(inventory_df)} rows")
        print(f"   Columns: {', '.join(inventory_df.columns.tolist())}")
        if len(inventory_df) > 0:
            print(f"   Sample row: {inventory_df.iloc[0].to_dict()}")
        results['inventory'] = True
    except Exception as e:
        print(f"❌ Error loading inventory table: {e}")
        results['inventory'] = False
    
    # Test lead_times table
    try:
        print("\n🚚 Loading lead_times table...")
        lead_times_df = load_lead_times(engine, limit=10)
        print(f"✅ Lead times table loaded: {len(lead_times_df)} rows")
        print(f"   Columns: {', '.join(lead_times_df.columns.tolist())}")
        if len(lead_times_df) > 0:
            print(f"   Sample row: {lead_times_df.iloc[0].to_dict()}")
        results['lead_times'] = True
    except Exception as e:
        print(f"❌ Error loading lead_times table: {e}")
        results['lead_times'] = False
    
    # Test sku_master table
    try:
        print("\n🏷️  Loading sku_master table...")
        sku_master_df = load_sku_master(engine, limit=10)
        print(f"✅ SKU master table loaded: {len(sku_master_df)} rows")
        print(f"   Columns: {', '.join(sku_master_df.columns.tolist())}")
        if len(sku_master_df) > 0:
            print(f"   Sample row: {sku_master_df.iloc[0].to_dict()}")
        results['sku_master'] = True
    except Exception as e:
        print(f"❌ Error loading sku_master table: {e}")
        results['sku_master'] = False
    
    return results


def main():
    print("\n" + "=" * 60)
    print("DATABASE CONNECTION AND LOADING TEST")
    print("=" * 60)
    
    # Test connection
    engine = test_connection()
    if engine is None:
        print("\n❌ Database connection failed. Please check your .env configuration.")
        print("\nRequired environment variables:")
        print("  - DB_USER")
        print("  - DB_PASSWORD")
        print("  - DB_HOST")
        print("  - DB_PORT")
        print("  - DB_NAME")
        return 1
    
    # Test table loading
    results = test_table_loading(engine)
    
    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    
    all_passed = all(results.values())
    for table, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{status}: {table}")
    
    if all_passed:
        print("\n🎉 All tests passed! Database is ready to use.")
        return 0
    else:
        print("\n⚠️  Some tests failed. Please check the errors above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())

