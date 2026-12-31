
from pathlib import Path
import duckdb

DATA_DIR = Path(__file__).resolve().parent
DB_FILE = DATA_DIR / "clean" / "harvestiq_reconciliation.duckdb"

connection = duckdb.connect(str(DB_FILE), read_only=True)

try:
    print("\nHARVESTIQ - SET ASIDE VERIFICATION")
    print("=" * 45)

    print("\n1. Total set-aside records:")

    total = connection.execute("""
        SELECT COUNT(*)
        FROM set_aside_records
    """).fetchone()[0]

    print(total)

    print("\n2. Reason-wise counts:")

    results = connection.execute("""
        SELECT reason, COUNT(*)
        FROM set_aside_records
        GROUP BY reason
        ORDER BY reason
    """).fetchall()

    for reason, count in results:
        print(f"{reason}: {count}")

    print("\n3. Duplicate source IDs:")

    duplicates = connection.execute("""
        SELECT COUNT(*) - COUNT(DISTINCT source_row_id)
        FROM set_aside_records
    """).fetchone()[0]

    print(duplicates)

    print("\n4. Privacy check:")

    columns = connection.execute("""
        SELECT column_name
        FROM information_schema.columns
        WHERE table_name = 'set_aside_records'
    """).fetchall()

    column_names = [c[0].upper() for c in columns]

    print("PARTY_NAME present:", "PARTY_NAME" in column_names)
    print("MOBILE present:", "MOBILE" in column_names)

    print("\nVerification complete.")

finally:
    connection.close()
