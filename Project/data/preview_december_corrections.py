
from pathlib import Path
import duckdb
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent
DB_FILE = DATA_DIR / "clean" / "harvestiq_reconciliation.duckdb"

con = duckdb.connect(str(DB_FILE), read_only=True)

try:
    # --------------------------------------------------
    # 1. LOAD ELIGIBLE DECEMBER RECORDS
    # --------------------------------------------------
    df = con.execute("""
        SELECT
            rowid AS source_row_id,
            TXN_NO,
            PARTY_CODE,
            VARIETY,
            GRADE,
            QTY,
            UNIT,
            RATE,
            AMOUNT,
            ADVANCE_ADJ,
            status
        FROM raw_table
        WHERE status IS NULL
           OR TRIM(status) = ''
        ORDER BY rowid
    """).fetchdf()

    exceptions = con.execute("""
        SELECT source_row_id
        FROM rate_exception_register
        WHERE review_status = 'pending'
    """).fetchdf()["source_row_id"].tolist()

    df["source_row_id"] = df["source_row_id"].astype(int)

    # --------------------------------------------------
    # 2. SAFE NUMERIC CONVERSION
    # --------------------------------------------------
    def number(value):
        if pd.isna(value):
            return None

        value = str(value).strip().replace(",", "")

        if value.lower() in ("", "none", "nan", "null"):
            return None

        try:
            return float(value)
        except (ValueError, TypeError):
            return None

    df["qty_numeric"] = df["QTY"].apply(number)
    df["rate_numeric"] = df["RATE"].apply(number)
    df["amount_numeric"] = df["AMOUNT"].apply(number)

    # --------------------------------------------------
    # 3. NORMALISE UNITS
    # --------------------------------------------------
    df["unit_normalized"] = (
        df["UNIT"].fillna("").astype(str).str.strip().str.upper()
    )

    def to_quintals(row):
        qty = row["qty_numeric"]
        unit = row["unit_normalized"]

        if qty is None:
            return None

        if unit == "QTL":
            return qty

        if unit == "BAG":
            return qty * 65 / 100

        if unit == "KG":
            return qty / 100

        return None

    df["proposed_qty_qtl"] = df.apply(to_quintals, axis=1)

    # --------------------------------------------------
    # 4. STANDARDISE VARIETY
    # --------------------------------------------------
    variety_map = {
        "BETTA": "Bette",
        "GORABALU": "Gorabalu",
        "GORBALU": "Gorabalu",
        "GORA": "Gorabalu",
        "RASI": "Rashi",
        "RASHI": "Rashi",
        "RASHI IDI": "Rashi",
        "SARAK": "Saraku",
    }

    df["proposed_variety"] = df["VARIETY"].apply(
        lambda value: variety_map.get(
            str(value).strip().upper(),
            str(value).strip()
        )
    )

    # --------------------------------------------------
    # 5. STANDARDISE GRADE
    # --------------------------------------------------
    grade_map = {
        "HALE": "Old",
        "HOSA": "New",
    }

    df["proposed_grade"] = df["GRADE"].apply(
        lambda value: grade_map.get(
            str(value).strip().upper(),
            str(value).strip()
        )
    )

    # --------------------------------------------------
    # 6. CLEAN ADVANCE ADJUSTMENT
    # --------------------------------------------------
    original_advance = df["ADVANCE_ADJ"]

    blank_advance_count = (
        original_advance.isna()
        | original_advance.astype(str).str.strip().str.lower().isin(
            ["", "none", "nan", "null"]
        )
    ).sum()

    df["proposed_advance"] = (
        original_advance.apply(number).fillna(0)
    )

    # --------------------------------------------------
    # 7. RATE CORRECTION PREVIEW
    # --------------------------------------------------
    df["rate_review_pending"] = (
        df["source_row_id"].isin(exceptions)
    )

    def proposed_rate(row):
        rate = row["rate_numeric"]

        if rate is None:
            return None

        # Do not automatically correct unresolved exceptions.
        if row["rate_review_pending"]:
            return rate

        # Proposed rule: recorded rates below 1000 are
        # multiplied by 100, subject to later validation.
        if rate < 1000:
            return rate * 100

        return rate

    df["proposed_rate"] = df.apply(proposed_rate, axis=1)

    # --------------------------------------------------
    # 8. TRUE RATE CALCULATION
    # --------------------------------------------------
    df["proposed_true_rate"] = (
        df["amount_numeric"] / df["proposed_qty_qtl"]
    )

    # --------------------------------------------------
    # 9. CHANGE DETECTION
    # --------------------------------------------------
    df["variety_changed"] = (
        df["VARIETY"].fillna("").astype(str).str.strip()
        != df["proposed_variety"]
    )

    df["grade_changed"] = (
        df["GRADE"].fillna("").astype(str).str.strip()
        != df["proposed_grade"]
    )

    df["rate_changed"] = (
        df["rate_numeric"].notna()
        & df["proposed_rate"].notna()
        & (df["rate_numeric"] != df["proposed_rate"])
    )

    df["advance_changed"] = (
        original_advance.apply(number).isna()
        | (
            original_advance.apply(number).notna()
            & (
                original_advance.apply(number)
                != df["proposed_advance"]
            )
        )
    )

    # --------------------------------------------------
    # 10. REPORT
    # --------------------------------------------------
    print("\nHARVESTIQ - UPDATED CORRECTION PREVIEW")
    print("=" * 85)

    print("\n1. ROW COUNTS")
    print("Rows being previewed:", len(df))
    print("Pending rate exceptions:", int(df["rate_review_pending"].sum()))

    print("\n2. UNIT COUNTS")
    print(df["unit_normalized"].value_counts().to_string())

    print("\n3. QUANTITY CONVERSION")
    print("Rows with valid converted quantity:",
          int(df["proposed_qty_qtl"].notna().sum()))
    print("Rows with missing converted quantity:",
          int(df["proposed_qty_qtl"].isna().sum()))

    print("\n4. VARIETY STANDARDISATION")
    print(
        df.groupby(["VARIETY", "proposed_variety"], dropna=False)
        .size()
        .to_string()
    )

    print("\n5. GRADE STANDARDISATION")
    print(
        df.groupby(["GRADE", "proposed_grade"], dropna=False)
        .size()
        .to_string()
    )

    print("\n6. ADVANCE ADJUSTMENT")
    print("Original blank/NULL advances:", int(blank_advance_count))
    print("Proposed zero advances:",
          int((df["proposed_advance"] == 0).sum()))
    print("Rows with comma-separated advances:",
          int(
              original_advance.astype(str).str.contains(
                  ",", regex=False, na=False
              ).sum()
          ))

    print("\n7. RATE CORRECTIONS")
    print("Rates proposed for multiplication by 100:",
          int(df["rate_changed"].sum()))

    print("\n8. FIELD CHANGE COUNTS")
    print("Variety changes:", int(df["variety_changed"].sum()))
    print("Grade changes:", int(df["grade_changed"].sum()))
    print("Rate changes:", int(df["rate_changed"].sum()))
    print("Advance changes:", int(df["advance_changed"].sum()))

    print("\n9. FOUR EXCEPTIONS - NOT AUTOMATICALLY CORRECTED")
    print(
        df[df["rate_review_pending"]][
            [
                "source_row_id",
                "TXN_NO",
                "PARTY_CODE",
                "rate_numeric",
                "proposed_rate",
                "rate_review_pending",
            ]
        ].to_string(index=False)
    )

    print("\n10. SAMPLE OF PROPOSED CORRECTIONS")
    print(
        df[
            [
                "source_row_id",
                "TXN_NO",
                "UNIT",
                "QTY",
                "proposed_qty_qtl",
                "RATE",
                "proposed_rate",
                "proposed_variety",
                "proposed_grade",
                "proposed_advance",
            ]
        ].head(15).to_string(index=False)
    )

    print("\n11. FINAL PREVIEW CHECK")
    print("Total rows:", len(df))
    print("Rows with valid quantity:",
          int(df["proposed_qty_qtl"].notna().sum()))
    print("Rows with missing rate:",
          int(df["rate_numeric"].isna().sum()))
    print("Rows with missing amount:",
          int(df["amount_numeric"].isna().sum()))

    print("\nPREVIEW ONLY: NO DATABASE VALUES WERE MODIFIED.")

finally:
    con.close()
