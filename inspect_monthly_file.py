import argparse
import csv
from pathlib import Path

parser = argparse.ArgumentParser(description="Inspect a HarvestIQ monthly CSV.")
parser.add_argument("csv_path", type=Path)
args = parser.parse_args()

with args.csv_path.open(encoding="utf-8-sig", newline="") as monthly_file:
    reader = csv.reader(monthly_file)
    headers = next(reader, [])
    row_count = sum(1 for row in reader if row)

print(f"File: {args.csv_path.name}")
print(f"Columns ({len(headers)}): {', '.join(headers)}")
print(f"Data rows (excluding the header): {row_count}")