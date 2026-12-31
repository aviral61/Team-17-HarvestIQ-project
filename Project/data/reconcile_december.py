
from pathlib import Path
import duckdb

# Project paths
DATA_DIR = Path(__file__).resolve().parent
CSV_FILE = DATA_DIR / "raw" / "TVAG_areca_2025_12.csv"
CLEAN_DIR = DATA_DIR / "clean"
DB_FILE = CLEAN_DIR / "harvestiq_reconciliation.duckdb"

CLEAN_DIR.mkdir(parents=True, exist_ok=True)

if not CSV_FILE.exists():
    raise FileNotFoundError(f"December CSV not found: {CSV_FILE}")

# Persistent DuckDB database
connection = duckdb.connect(str(DB_FILE))

try:
    # Load December data only once.
    table_exists = connection.execute("""
        SELECT COUNT(*)
        FROM information_schema.tables
        WHERE table_name = 'raw_table'
    """).fetchone()[0]

    if not table_exists:
        connection.execute("""
            CREATE TABLE raw_table AS
            SELECT *
            FROM read_csv(
                ?,
                header = true,
                all_varchar = true
            )
        """, [str(CSV_FILE)])

        connection.execute("""
            ALTER TABLE raw_table
            ADD COLUMN status VARCHAR DEFAULT ''
        """)

        print("December 2025 data loaded successfully.")

    else:
        print("Existing raw_table found. Keeping existing labels.")

    # Baseline row count
    total = connection.execute("""
        SELECT COUNT(*) FROM raw_table
    """).fetchone()[0]

    print(f"\nTotal raw rows: {total}")

    # Count rows by status
    results = connection.execute("""
        SELECT
            status,
            COUNT(*) AS row_count
        FROM raw_table
        GROUP BY status
        ORDER BY status
    """).fetchall()

    print("\nRow status baseline:")

    for status, count in results:
        print(f"{repr(status)} : {count}")

    blank_count = connection.execute("""
        SELECT COUNT(*)
        FROM raw_table
        WHERE status IS NULL OR TRIM(status) = ''
    """).fetchone()[0]

    print(f"\nBlank status rows: {blank_count}")
    print(f"Total raw rows: {total}")

finally:
    connection.close()
