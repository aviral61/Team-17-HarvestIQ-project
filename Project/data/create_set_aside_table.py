
from pathlib import Path
import duckdb

# --------------------------------------------------
# 1. DATABASE LOCATION
# --------------------------------------------------

DATA_DIR = Path(__file__).resolve().parent
DB_FILE = DATA_DIR / "clean" / "harvestiq_reconciliation.duckdb"

if not DB_FILE.exists():
    raise FileNotFoundError(f"Database not found: {DB_FILE}")

connection = duckdb.connect(str(DB_FILE))

try:
    print("\nHARVESTIQ - SET ASIDE TABLE CREATION")
    print("=" * 55)

    # --------------------------------------------------
    # 2. CREATE SET-ASIDE TABLE
    # --------------------------------------------------

    connection.execute("""
        CREATE TABLE IF NOT EXISTS set_aside_records (
            source_row_id BIGINT PRIMARY KEY,
            TXN_NO VARCHAR,
            PARTY_CODE VARCHAR,
            TXN_DATE VARCHAR,
            TYPE VARCHAR,
            VARIETY VARCHAR,
            GRADE VARCHAR,
            QTY VARCHAR,
            UNIT VARCHAR,
            RATE VARCHAR,
            AMOUNT VARCHAR,
            MARKET VARCHAR,
            PAY_DATE VARCHAR,
            REMARKS VARCHAR,
            MEMBER_NO VARCHAR,
            ADVANCE_ADJ VARCHAR,
            reason VARCHAR NOT NULL
        )
    """)

    print("\nSet-aside table created or already exists.")

    # --------------------------------------------------
    # 3. IDENTIFY DUPLICATE EXTRA ROWS
    # --------------------------------------------------

    connection.execute("""
        CREATE TEMP TABLE duplicate_candidates AS

        SELECT *
        FROM (
            SELECT
                rowid AS source_row_id,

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
        )

        WHERE duplicate_rank > 1
    """)

    duplicate_count = connection.execute("""
        SELECT COUNT(*)
        FROM duplicate_candidates
    """).fetchone()[0]

    print(f"Duplicate extra rows identified: {duplicate_count}")

    # --------------------------------------------------
    # 4. IDENTIFY TEST / DEMO ROWS
    # --------------------------------------------------

    connection.execute("""
        CREATE TEMP TABLE test_candidates AS

        SELECT rowid AS source_row_id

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
    """)

    test_count = connection.execute("""
        SELECT COUNT(*)
        FROM test_candidates
    """).fetchone()[0]

    print(f"Test/demo candidates identified: {test_count}")

    # --------------------------------------------------
    # 5. INSERT DUPLICATE RECORDS
    # --------------------------------------------------

    connection.execute("""
        INSERT INTO set_aside_records (
            source_row_id,
            TXN_NO,
            PARTY_CODE,
            TXN_DATE,
            TYPE,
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
            reason
        )

        SELECT
            r.rowid,
            r.TXN_NO,
            r.PARTY_CODE,
            r.TXN_DATE,
            r.TYPE,
            r.VARIETY,
            r.GRADE,
            r.QTY,
            r.UNIT,
            r.RATE,
            r.AMOUNT,
            r.MARKET,
            r.PAY_DATE,
            r.REMARKS,
            r.MEMBER_NO,
            r.ADVANCE_ADJ,
            'exact duplicate'

        FROM raw_table r

        INNER JOIN duplicate_candidates d
            ON r.rowid = d.source_row_id

        WHERE NOT EXISTS (
            SELECT 1
            FROM set_aside_records s
            WHERE s.source_row_id = r.rowid
        )
    """)

    # --------------------------------------------------
    # 6. INSERT TEST / DEMO RECORDS
    # --------------------------------------------------

    connection.execute("""
        INSERT INTO set_aside_records (
            source_row_id,
            TXN_NO,
            PARTY_CODE,
            TXN_DATE,
            TYPE,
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
            reason
        )

        SELECT
            r.rowid,
            r.TXN_NO,
            r.PARTY_CODE,
            r.TXN_DATE,
            r.TYPE,
            r.VARIETY,
            r.GRADE,
            r.QTY,
            r.UNIT,
            r.RATE,
            r.AMOUNT,
            r.MARKET,
            r.PAY_DATE,
            r.REMARKS,
            r.MEMBER_NO,
            r.ADVANCE_ADJ,
            'test row'

        FROM raw_table r

        INNER JOIN test_candidates t
            ON r.rowid = t.source_row_id

        WHERE NOT EXISTS (
            SELECT 1
            FROM set_aside_records s
            WHERE s.source_row_id = r.rowid
        )
    """)

    # --------------------------------------------------
    # 7. VERIFY SET-ASIDE RECORDS
    # --------------------------------------------------

    print("\nSET-ASIDE REASON SUMMARY")
    print("-" * 40)

    reasons = connection.execute("""
        SELECT
            reason,
            COUNT(*) AS total_rows
        FROM set_aside_records
        GROUP BY reason
        ORDER BY reason
    """).fetchall()

    for reason, count in reasons:
        print(f"{reason}: {count}")

    total = connection.execute("""
        SELECT COUNT(*)
        FROM set_aside_records
    """).fetchone()[0]

    print("\nTotal set-aside records:", total)

    # --------------------------------------------------
    # 8. PRIVACY CHECK
    # --------------------------------------------------

    columns = connection.execute("""
        SELECT column_name
        FROM information_schema.columns
        WHERE table_name = 'set_aside_records'
    """).fetchall()

    column_names = [column[0].upper() for column in columns]

    if "PARTY_NAME" in column_names or "MOBILE" in column_names:
        raise RuntimeError("Privacy check failed!")

    print("\nPrivacy check passed.")
    print("PARTY_NAME and MOBILE are not included.")

    print("\nSet-aside table creation completed.")

finally:
    connection.close()
