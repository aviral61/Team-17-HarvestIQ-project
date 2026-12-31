
from pathlib import Path
import duckdb
import pandas as pd

DB_FILE = (
    Path(__file__).resolve().parent
    / "clean"
    / "harvestiq_reconciliation.duckdb"
)

con = duckdb.connect(str(DB_FILE), read_only=True)

try:
    df = con.execute("""
        SELECT
            rowid AS source_row_id,
            TXN_NO,
            PARTY_CODE,
            TRY_CAST(REPLACE(QTY, ',', '') AS DOUBLE) AS qty,
            UPPER(TRIM(UNIT)) AS unit,
            TRY_CAST(REPLACE(RATE, ',', '') AS DOUBLE) AS recorded_rate,
            TRY_CAST(REPLACE(AMOUNT, ',', '') AS DOUBLE) AS amount
        FROM raw_table
        WHERE status IS NULL OR TRIM(status) = ''
    """).fetchdf()

    exception_ids = con.execute("""
        SELECT source_row_id
        FROM rate_exception_register
        WHERE review_status = 'pending'
    """).fetchdf()["source_row_id"].tolist()

    def convert_qty(row):
        if row["unit"] == "QTL":
            return row["qty"]
        if row["unit"] == "BAG":
            return row["qty"] * 65 / 100
        if row["unit"] == "KG":
            return row["qty"] / 100
        return None

    df["qty_qtl"] = df.apply(convert_qty, axis=1)

    df["actual_rate_per_qtl"] = (
        df["amount"] / df["qty_qtl"]
    )

    df["rate_ratio"] = (
        df["actual_rate_per_qtl"] / df["recorded_rate"]
    )

    df["is_exception"] = df["source_row_id"].isin(exception_ids)

    candidates = df[
        (df["recorded_rate"] < 1000)
        & (~df["is_exception"])
    ].copy()

    candidates["conversion_supported"] = (
        candidates["rate_ratio"].between(90, 110)
    )

    supported = candidates[candidates["conversion_supported"]]
    unsupported = candidates[~candidates["conversion_supported"]]

    print("\nHARVESTIQ - RATE CONVERSION VALIDATION")
    print("=" * 100)

    print("\n1. SUMMARY")
    print("All eligible rows:", len(df))
    print("Rate conversion candidates:", len(candidates))
    print("Conversions supported (ratio 90-110):", len(supported))
    print("Conversions needing investigation:", len(unsupported))

    print("\n2. UNSUPPORTED RATE CONVERSIONS")
    if unsupported.empty:
        print("No unsupported candidates found.")
    else:
        print(
            unsupported[
                [
                    "source_row_id",
                    "TXN_NO",
                    "PARTY_CODE",
                    "qty",
                    "unit",
                    "recorded_rate",
                    "amount",
                    "actual_rate_per_qtl",
                    "rate_ratio",
                ]
            ].to_string(index=False)
        )

    print("\n3. RATE RATIO DISTRIBUTION")
    print(candidates["rate_ratio"].describe().to_string())

    print("\n4. FOUR REGISTERED EXCEPTIONS")
    print(
        df[df["is_exception"]][
            [
                "source_row_id",
                "TXN_NO",
                "recorded_rate",
                "actual_rate_per_qtl",
                "rate_ratio",
            ]
        ].to_string(index=False)
    )

    print("\nREAD-ONLY VALIDATION: DATABASE NOT MODIFIED.")

finally:
    con.close()
