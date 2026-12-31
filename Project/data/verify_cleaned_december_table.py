
from pathlib import Path
import duckdb

DB_FILE = (
    Path(__file__).resolve().parent
    / "clean"
    / "harvestiq_reconciliation.duckdb"
)

con = duckdb.connect(str(DB_FILE), read_only=True)

try:
    print("\nCLEANED TABLE VERIFICATION")
    print("=" * 60)

    print("\n1. Table row count")
    print(con.execute("""
        SELECT COUNT(*) AS total_rows
        FROM cleaned_december_records
    """).fetchdf().to_string(index=False))

    print("\n2. Proposed status counts")
    print(con.execute("""
        SELECT proposed_status, COUNT(*) AS row_count
        FROM cleaned_december_records
        GROUP BY proposed_status
        ORDER BY proposed_status
    """).fetchdf().to_string(index=False))

    print("\n3. Pending exceptions")
    print(con.execute("""
        SELECT source_row_id, TXN_NO, PARTY_CODE,
               RATE, rate_clean, review_status
        FROM cleaned_december_records
        WHERE is_pending_rate_exception = TRUE
        ORDER BY source_row_id
    """).fetchdf().to_string(index=False))

    print("\n4. Confirm private columns are absent")
    columns = con.execute("""
        SELECT column_name
        FROM information_schema.columns
        WHERE table_name = 'cleaned_december_records'
    """).fetchdf()["column_name"].tolist()

    print("PARTY_NAME present:", "PARTY_NAME" in columns)
    print("MOBILE present:", "MOBILE" in columns)

    print("\n5. Confirm original raw row count")
    print(con.execute("""
        SELECT COUNT(*) AS raw_rows
        FROM raw_table
    """).fetchdf().to_string(index=False))

    print("\nREAD-ONLY VERIFICATION COMPLETE.")

finally:
    con.close()
