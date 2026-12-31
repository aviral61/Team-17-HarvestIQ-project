
from pathlib import Path
import duckdb

# --------------------------------------------------
# 1. DATABASE PATH
# --------------------------------------------------

DATA_DIR = Path(__file__).resolve().parent
DB_FILE = DATA_DIR / "clean" / "harvestiq_reconciliation.duckdb"

if not DB_FILE.exists():
    raise FileNotFoundError(f"Database not found: {DB_FILE}")

connection = duckdb.connect(str(DB_FILE), read_only=True)

try:
    print("\nHARVESTIQ - CORRECTED DATA INSPECTION")
    print("=" * 55)

    # --------------------------------------------------
    # 2. EXACT DUPLICATE DETECTION
    # --------------------------------------------------

    duplicate_result = connection.execute("""
        WITH duplicate_groups AS (
            SELECT
                TXN_NO, TXN_DATE, TYPE, PARTY_CODE, PARTY_NAME,
                MOBILE, VILLAGE, VARIETY, GRADE, QTY, UNIT,
                RATE, AMOUNT, MARKET, PAY_DATE, REMARKS,
                MEMBER_NO, ADVANCE_ADJ,
                COUNT(*) AS copies
            FROM raw_table
            GROUP BY ALL
            HAVING COUNT(*) > 1
        )
        SELECT
            COUNT(*) AS duplicate_groups,
            COALESCE(SUM(copies - 1), 0) AS extra_duplicate_rows
        FROM duplicate_groups
    """).fetchone()

    # --------------------------------------------------
    # 3. TEST / DEMO DETECTION
    # --------------------------------------------------

    test_rows = connection.execute("""
        SELECT COUNT(*)
        FROM raw_table
        WHERE regexp_matches(
            lower(concat_ws(' ',
                TXN_NO, TXN_DATE, TYPE, PARTY_CODE,
                PARTY_NAME, MOBILE, VILLAGE, VARIETY,
                GRADE, QTY, UNIT, RATE, AMOUNT,
                MARKET, PAY_DATE, REMARKS,
                MEMBER_NO, ADVANCE_ADJ
            )),
            '(demo|test entry|sample|dummy)'
        )
    """).fetchone()[0]

    # --------------------------------------------------
    # 4. ADVANCE-ONLY DETECTION
    # --------------------------------------------------

    advance_rows = connection.execute("""
        SELECT COUNT(*)
        FROM raw_table
        WHERE (
            TRY_CAST(NULLIF(TRIM(QTY), '') AS DECIMAL(18, 6)) <= 0
            OR NULLIF(TRIM(QTY), '') IS NULL
        )
        AND TRY_CAST(
            NULLIF(
                REPLACE(TRIM(ADVANCE_ADJ), ',', ''),
                ''
            ) AS DECIMAL(18, 2)
        ) > 0
    """).fetchone()[0]

    # --------------------------------------------------
    # 5. PAYMENT DATE VALIDATION
    # --------------------------------------------------

    date_results = connection.execute("""
        WITH parsed AS (
            SELECT
                TRIM(COALESCE(PAY_DATE, '')) AS original_date,

                COALESCE(
                    TRY_STRPTIME(TRIM(PAY_DATE), '%Y-%m-%d'),
                    TRY_STRPTIME(TRIM(PAY_DATE), '%d-%m-%Y'),
                    TRY_STRPTIME(TRIM(PAY_DATE), '%d-%b-%y'),
                    TRY_STRPTIME(TRIM(PAY_DATE), '%d-%m-%y'),
                    TRY_STRPTIME(TRIM(PAY_DATE), '%d/%m/%Y')
                ) AS parsed_date

            FROM raw_table
        )

        SELECT
            COUNT(*) FILTER (
                WHERE original_date = ''
            ) AS blank_dates,

            COUNT(*) FILTER (
                WHERE original_date <> ''
                AND parsed_date IS NULL
            ) AS invalid_or_unrecognized,

            COUNT(*) FILTER (
                WHERE parsed_date IS NOT NULL
            ) AS parsed_dates

        FROM parsed
    """).fetchone()

    # --------------------------------------------------
    # 6. PRINT INSPECTION RESULTS
    # --------------------------------------------------

    total_rows = connection.execute("""
        SELECT COUNT(*) FROM raw_table
    """).fetchone()[0]

    print(f"\nTotal raw rows: {total_rows}")

    print("\nDUPLICATE INSPECTION")
    print("-" * 35)
    print(f"Duplicate groups: {duplicate_result[0]}")
    print(f"Extra duplicate rows: {duplicate_result[1]}")

    print("\nTEST / DEMO INSPECTION")
    print("-" * 35)
    print(f"Test/demo candidates: {test_rows}")

    print("\nADVANCE-ONLY INSPECTION")
    print("-" * 35)
    print(f"Advance-only candidates: {advance_rows}")

    print("\nPAY_DATE INSPECTION")
    print("-" * 35)
    print(f"Blank dates: {date_results[0]}")
    print(f"Invalid/unrecognized dates: {date_results[1]}")
    print(f"Parsed dates: {date_results[2]}")

    # --------------------------------------------------
    # 7. DISPLAY UNRECOGNIZED DATES
    # --------------------------------------------------

    print("\nUnrecognized nonblank dates (maximum 15):")

    samples = connection.execute("""
        SELECT DISTINCT TRIM(PAY_DATE)
        FROM raw_table
        WHERE TRIM(COALESCE(PAY_DATE, '')) <> ''
        AND COALESCE(
            TRY_STRPTIME(TRIM(PAY_DATE), '%Y-%m-%d'),
            TRY_STRPTIME(TRIM(PAY_DATE), '%d-%m-%Y'),
            TRY_STRPTIME(TRIM(PAY_DATE), '%d-%b-%y'),
            TRY_STRPTIME(TRIM(PAY_DATE), '%d-%m-%y'),
            TRY_STRPTIME(TRIM(PAY_DATE), '%d/%m/%Y')
        ) IS NULL
        LIMIT 15
    """).fetchall()

    if samples:
        for sample in samples:
            print(sample[0])
    else:
        print("No unrecognized nonblank dates found.")

    print("\n" + "=" * 55)
    print("Inspection complete. No records were modified.")

finally:
    connection.close()
