
from pathlib import Path
import duckdb

DB_FILE = (
    Path(__file__).resolve().parent
    / "clean"
    / "harvestiq_reconciliation.duckdb"
)

con = duckdb.connect(str(DB_FILE), read_only=True)

try:
    print("\nSET-ASIDE MAPPING VERIFICATION")
    print("=" * 70)

    result = con.execute("""
        SELECT
            s.source_row_id,
            s.TXN_NO,
            s.PARTY_CODE,
            s.reason,
            r.TXN_NO AS raw_txn_no,
            r.PARTY_CODE AS raw_party_code,
            r.status AS raw_status,
            r.QTY,
            r.UNIT,
            r.RATE,
            r.AMOUNT
        FROM set_aside_records s
        LEFT JOIN raw_table r
            ON r.rowid = s.source_row_id
        ORDER BY s.source_row_id
    """).fetchdf()

    print(result.to_string(index=False))

    print("\nCHECKING TEST/DEMO TRANSACTIONS")
    print("-" * 70)

    check = con.execute("""
        SELECT
            rowid AS source_row_id,
            TXN_NO,
            PARTY_CODE,
            QTY,
            UNIT,
            RATE,
            status
        FROM raw_table
        WHERE TXN_NO IN ('TV10313', 'TV10335')
        ORDER BY TXN_NO, rowid
    """).fetchdf()

    print(check.to_string(index=False))

finally:
    con.close()
