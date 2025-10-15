# main.py
from pathlib import Path
import sys
import argparse
import pandas as pd
from data_checks import validate_all, DataValidationError
from data_loader import load_data
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

DATA_DIR = Path(__file__).parent / "data"

FILES = {
    "sales": "sales.csv",
    "inventory": "inventory.csv",
    "lead_times": "lead_times.csv",
    "sku_master": "sku_master.csv",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Load and validate inventory data from CSV or database")
    parser.add_argument("--source", type=str, choices=["csv", "db"], default="csv",
                        help="Data source: 'csv' for local files or 'db' for database")
    parser.add_argument("--start-date", dest="start_date", type=str, default=None,
                        help="Start date for sales data (DB mode only, YYYY-MM-DD)")
    parser.add_argument("--end-date", dest="end_date", type=str, default=None,
                        help="End date for sales data (DB mode only, YYYY-MM-DD)")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    
    print(f"Loading data from: {args.source.upper()}")
    loaded = {}
    
    try:
        if args.source == "db":
            # Load from database
            sales, inventory, lead_times, sku_master = load_data(
                source="db",
                start_date=args.start_date,
                end_date=args.end_date,
            )
            loaded["sales"] = sales
            loaded["inventory"] = inventory
            loaded["lead_times"] = lead_times
            loaded["sku_master"] = sku_master
            
            print(f"sales: {len(sales)} rows")
            print(f"inventory: {len(inventory)} rows")
            print(f"lead_times: {len(lead_times)} rows")
            print(f"sku_master: {len(sku_master)} rows")
        else:
            # Load from CSV files
            print(f"Reading CSVs from: {DATA_DIR.resolve()}")
            for name, fname in FILES.items():
                path = DATA_DIR / fname
                try:
                    df = pd.read_csv(path)
                    loaded[name] = df
                    print(f"{fname}: {len(df)} rows")
                except FileNotFoundError:
                    print(f"{fname}: MISSING")
                    loaded[name] = pd.DataFrame()
                except Exception as e:
                    print(f"{fname}: ERROR -> {e}")
                    loaded[name] = pd.DataFrame()
    except Exception as e:
        print(f"Error loading data: {e}")
        return 1

    # Optional: run data validations; raise on error
    try:
        validate_all(
            sales=loaded.get("sales", pd.DataFrame()),
            inventory=loaded.get("inventory", pd.DataFrame()),
            lead_times=loaded.get("lead_times", pd.DataFrame()),
            sku_master=loaded.get("sku_master", pd.DataFrame()),
        )
        print("Data validation: OK")
    except DataValidationError as e:
        print(f"Data validation failed: {e}")
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())