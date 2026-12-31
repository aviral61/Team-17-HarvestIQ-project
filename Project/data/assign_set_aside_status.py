
from pathlib import Path
import duckdb

DB_FILE = (
    Path(__file__).resolve().parent
    / "clean"
    / "harvestiq_reconciliation.duckdb"
)

con = duckdb.connect(str(DB_FILE))

try:
    print("\nHARVESTIQ - SET-ASIDE STATUS ASSIGNMENT")
    print("=" * 55)

    # Confirm that exactly six records are present.
    set_aside_count = con.execute("""
        SELECT COUNT(*)
        FROM set_aside_records
    """).fetchone()[0]

    if set_aside_count != 6:
        raise ValueError(
            f"Expected 6 set-aside records, found {set_aside_count}"
        )

    con.execute("BEGIN TRANSACTION")

    # Assign set-aside status to the six identified raw rows.
    con.execute("""
        UPDATE raw_table
        SET status = 'set aside'
        WHERE rowid IN (
            SELECT source_row_id
            FROM set_aside_records
        )
    """)

    updated_count = con.execute("""
        SELECT COUNT(*)
        FROM raw_table
        WHERE status = 'set aside'
    """).fetchone()[0]

    if updated_count != 6:
        raise ValueError(
            f"Expected 6 updated rows, found {updated_count}"
        )

    con.execute("COMMIT")

    print("\nSTATUS COUNTS")
    print("-" * 40)

    results = con.execute("""
        SELECT
            COALESCE(NULLIF(TRIM(status), ''), 'blank') AS status,
            COUNT(*) AS total
        FROM raw_table
        GROUP BY 1
        ORDER BY 1
    """).fetchdf()

    print(results.to_string(index=False))

    print("\nSet-aside statuses assigned:", updated_count)
    print("Original raw values preserved.")

except Exception as error:
    try:
        con.execute("ROLLBACK")
    except Exception:
        pass

    print("ERROR:", error)
    raise

finally:
    con.close()
