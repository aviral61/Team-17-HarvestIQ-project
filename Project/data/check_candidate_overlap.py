
from pathlib import Path
import duckdb

DATA_DIR = Path(__file__).resolve().parent
DB_FILE = DATA_DIR / "clean" / "harvestiq_reconciliation.duckdb"

connection = duckdb.connect(str(DB_FILE), read_only=True)

try:
    print("\nHARVESTIQ - CANDIDATE OVERLAP CHECK")
    print("=" * 50)

    result = connection.execute("""
        WITH ranked AS (
            SELECT
                rowid AS source_row_id,

                TXN_NO,
                TXN_DATE,
                TYPE,
                PARTY_CODE,
                PARTY_NAME,
                MOBILE,
                VILLAGE,
                VARIETY,
                GRADE,
                QTY,
                UNIT,
                RATE,
                AMOUNT,
                MARKET,
                PAY_DATE,
                REMARKS,
                MEMBER_NO,
                ADVANCE_ADJ,

                ROW_NUMBER() OVER (
                    PARTITION BY
                        TXN_NO, TXN_DATE, TYPE, PARTY_CODE,
                        PARTY_NAME, MOBILE, VILLAGE, VARIETY,
                        GRADE, QTY, UNIT, RATE, AMOUNT,
                        MARKET, PAY_DATE, REMARKS,
                        MEMBER_NO, ADVANCE_ADJ
                    ORDER BY rowid
                ) AS duplicate_rank

            FROM raw_table
        ),

        candidates AS (
            SELECT
                source_row_id,

                CASE
                    WHEN duplicate_rank > 1
                    THEN 1 ELSE 0
                END AS is_duplicate,

                CASE
                    WHEN regexp_matches(
                        lower(concat_ws(' ',
                            TXN_NO, TXN_DATE, TYPE, PARTY_CODE,
                            PARTY_NAME, MOBILE, VILLAGE, VARIETY,
                            GRADE, QTY, UNIT, RATE, AMOUNT,
                            MARKET, PAY_DATE, REMARKS,
                            MEMBER_NO, ADVANCE_ADJ
                        )),
                        '(demo|test entry|sample|dummy)'
                    )
                    THEN 1 ELSE 0
                END AS is_test_demo

            FROM ranked
        )

        SELECT
            COUNT(*) FILTER (
                WHERE is_duplicate = 1
                AND is_test_demo = 1
            ) AS both_categories,

            COUNT(*) FILTER (
                WHERE is_duplicate = 1
                AND is_test_demo = 0
            ) AS duplicate_only,

            COUNT(*) FILTER (
                WHERE is_duplicate = 0
                AND is_test_demo = 1
            ) AS test_demo_only

        FROM candidates
    """).fetchone()

    print(f"Rows in both categories: {result[0]}")
    print(f"Duplicate-only rows: {result[1]}")
    print(f"Test/demo-only rows: {result[2]}")

    print("\nNo records were modified.")

finally:
    connection.close()
