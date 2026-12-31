
from pathlib import Path
import duckdb

DB_FILE = (
    Path(__file__).resolve().parent
    / "clean"
    / "harvestiq_reconciliation.duckdb"
)

EXCEPTIONS = [
    (
        242,
        "TV10023",
        "F1247",
        "Amount is approximately quantity in Qtl multiplied by recorded rate and 10.",
        "Confirm the intended rate conversion and amount."
    ),
    (
        276,
        "TV10147",
        "F1314",
        "Amount is approximately quantity multiplied by recorded rate and 1000.",
        "Confirm the intended rate conversion and amount."
    ),
    (
        45,
        "TV10202",
        "F1169",
        "Amount is approximately quantity multiplied by recorded rate and 1000.",
        "Confirm the intended rate conversion and amount."
    ),
    (
        263,
        "TV10361",
        "B5",
        "Amount is approximately 90 percent of quantity multiplied by recorded rate and 100.",
        "Confirm the intended rate conversion and amount."
    ),
]

con = duckdb.connect(str(DB_FILE))

try:
    con.execute("""
        CREATE TABLE IF NOT EXISTS rate_exception_register (
            source_row_id BIGINT PRIMARY KEY,
            TXN_NO VARCHAR,
            PARTY_CODE VARCHAR,
            observed_issue VARCHAR,
            review_question VARCHAR,
            review_status VARCHAR DEFAULT 'pending'
        )
    """)

    for record in EXCEPTIONS:
        con.execute("""
            INSERT INTO rate_exception_register (
                source_row_id,
                TXN_NO,
                PARTY_CODE,
                observed_issue,
                review_question,
                review_status
            )
            SELECT ?, ?, ?, ?, ?, 'pending'
            WHERE NOT EXISTS (
                SELECT 1
                FROM rate_exception_register
                WHERE source_row_id = ?
            )
        """, [*record, record[0]])

    print("\nRATE EXCEPTION REGISTER")
    print("=" * 90)

    result = con.execute("""
        SELECT *
        FROM rate_exception_register
        ORDER BY source_row_id
    """).fetchdf()

    print(result.to_string(index=False))

    print("\nTOTAL REGISTERED:", len(result))
    print("Existing review decisions have not been overwritten.")

finally:
    con.close()
