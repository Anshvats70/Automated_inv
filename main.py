# main.py
from pathlib import Path
import sys
import pandas as pd
from data_checks import validate_all, DataValidationError

DATA_DIR = Path(__file__).parent / "data"

FILES = {
    "sales": "sales.csv",
    "inventory": "inventory.csv",
    "lead_times": "lead_times.csv",
    "sku_master": "sku_master.csv",
}

def main() -> int:
    print(f"Reading CSVs from: {DATA_DIR.resolve()}")
    loaded = {}
    for name, fname in FILES.items():
        path = DATA_DIR / fname
        try:
            df = pd.read_csv(path)
            loaded[name] = df
            print(f"{fname}: {len(df)} rows")
        except FileNotFoundError:
            print(f"{fname}: MISSING")
        except Exception as e:
            print(f"{fname}: ERROR -> {e}")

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