
from pathlib import Path
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent
RAW_FILE = DATA_DIR / "raw" / "TVAG_areca_2025_12.csv"

TRANSACTIONS = [
    "TV10023",
    "TV10147",
    "TV10202",
    "TV10361",
]

if not RAW_FILE.exists():
    raise FileNotFoundError(f"Original CSV not found: {RAW_FILE}")

df = pd.read_csv(RAW_FILE, dtype=str, keep_default_na=False)

# Do not display personal information.
private_columns = ["PARTY_NAME", "MOBILE"]
safe_columns = [
    col for col in df.columns
    if col.upper() not in private_columns
]

print("\nHARVESTIQ - ORIGINAL CSV VERIFICATION")
print("=" * 100)

for txn in TRANSACTIONS:
    matches = df[
        df["TXN_NO"].astype(str).str.strip() == txn
    ]

    print(f"\nTRANSACTION: {txn}")
    print("-" * 100)

    if matches.empty:
        print("NOT FOUND in original CSV")
        continue

    print(matches[safe_columns].to_string(index=False))

print("\nVerification complete. Original CSV was only read, not modified.")
