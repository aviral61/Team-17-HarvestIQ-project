
from pathlib import Path
import duckdb

DATA_DIR = Path(__file__).resolve().parent
DB_FILE = DATA_DIR / "clean" / "harvestiq_reconciliation.duckdb"

connection = duckdb.connect(str(DB_FILE), read_only=True)

try:
    print("\nHARVESTIQ - RATE EXCEPTION INSPECTION")
    print("=" * 65)

    results = connection.execute("""
        WITH source AS (
            SELECT
                ROW_NUMBER() OVER () AS inspection_row,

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
                    ORDER BY TXN_NO
                ) AS duplicate_rank

            FROM raw_table
        ),

        calculated AS (
            SELECT
                inspection_row,
                TXN_NO,
                PARTY_CODE,
                UPPER(TRIM(UNIT)) AS unit,

                TRY_CAST(
                    REPLACE(TRIM(QTY), ',', '')
                    AS DECIMAL(18, 4)
                ) AS quantity,

                TRY_CAST(
                    REPLACE(TRIM(RATE), ',', '')
                    AS DECIMAL(18, 4)
                ) AS recorded_rate,

                TRY_CAST(
                    REPLACE(TRIM(AMOUNT), ',', '')
                    AS DECIMAL(18, 2)
                ) AS amount,

                duplicate_rank,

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
                    THEN TRUE ELSE FALSE
                END AS is_test_demo

            FROM source
        ),

        final_calculation AS (
            SELECT
                *,

                CASE
                    WHEN unit = 'QTL' THEN quantity
                    WHEN unit = 'BAG' THEN quantity * 65 / 100
                    WHEN unit = 'KG' THEN quantity / 100
                END AS quantity_qtl

            FROM calculated
        )

        SELECT
            inspection_row,
            TXN_NO,
            PARTY_CODE,
            unit,
            quantity,
            recorded_rate,
            amount,

            ROUND(
                amount / NULLIF(quantity_qtl, 0),
                2
            ) AS calculated_rate,

            ROUND(
                (
                    amount / NULLIF(quantity_qtl, 0)
                ) / NULLIF(recorded_rate, 0),
                2
            ) AS conversion_ratio,

            CASE
                WHEN duplicate_rank > 1 THEN 'duplicate'
                WHEN is_test_demo THEN 'test/demo'
                ELSE 'other'
            END AS candidate_category

        FROM final_calculation

        WHERE recorded_rate > 0
          AND recorded_rate < 1000
          AND quantity_qtl > 0
          AND amount IS NOT NULL
          AND (
              (
                  amount / NULLIF(quantity_qtl, 0)
              ) / NULLIF(recorded_rate, 0)
          ) NOT BETWEEN 90 AND 110

        ORDER BY inspection_row
    """).fetchall()

    print(f"\nNumber of exception rows: {len(results)}")

    for row in results:
        print("\n-------------------------------------------")
        print(f"Inspection row: {row[0]}")
        print(f"Transaction number: {row[1]}")
        print(f"Party code: {row[2]}")
        print(f"Unit: {row[3]}")
        print(f"Quantity: {row[4]}")
        print(f"Recorded rate: {row[5]}")
        print(f"Amount: {row[6]}")
        print(f"Calculated rate: {row[7]}")
        print(f"Conversion ratio: {row[8]}")
        print(f"Candidate category: {row[9]}")

    print("\nInspection complete. No records were modified.")

finally:
    connection.close()
