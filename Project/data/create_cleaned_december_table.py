
from pathlib import Path
import duckdb
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent
DB_FILE = DATA_DIR / "clean" / "harvestiq_reconciliation.duckdb"

con = duckdb.connect(str(DB_FILE))

try:
    print("\nHARVESTIQ - CREATE CLEANED DECEMBER TABLE")
    print("=" * 65)

    # Read only rows that have not been set aside.
    raw = con.execute("""
        SELECT
            rowid AS source_row_id,
            TXN_NO,
            TXN_DATE,
            TYPE,
            PARTY_CODE,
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
            ADVANCE_ADJ
        FROM raw_table
        WHERE status IS NULL OR TRIM(status) = ''
        ORDER BY rowid
    """).fetchdf()

    exceptions = con.execute("""
        SELECT source_row_id
        FROM rate_exception_register
        WHERE review_status = 'pending'
    """).fetchdf()["source_row_id"].tolist()

    df = raw.copy()

    def number(value):
        if pd.isna(value):
            return None
        value = str(value).strip().replace(",", "")
        if value == "":
            return None
        try:
            return float(value)
        except ValueError:
            return None

    # Parse original numeric fields.
    df["qty_original_numeric"] = df["QTY"].apply(number)
    df["rate_original_numeric"] = df["RATE"].apply(number)
    df["amount_numeric"] = df["AMOUNT"].apply(number)

    df["advance_original_numeric"] = df["ADVANCE_ADJ"].apply(number)
    df["advance_clean"] = df["advance_original_numeric"].fillna(0)

    # Convert quantities to quintals.
    df["unit_clean"] = df["UNIT"].astype(str).str.strip().str.upper()

    def quantity_to_qtl(row):
        qty = row["qty_original_numeric"]
        unit = row["unit_clean"]

        if qty is None:
            return None
        if unit == "QTL":
            return qty
        if unit == "BAG":
            return qty * 65 / 100
        if unit == "KG":
            return qty / 100
        return None

    df["qty_qtl"] = df.apply(quantity_to_qtl, axis=1)

    # Standardise variety names.
    variety_map = {
        "BETTA": "Bette",
        "GORA": "Gorabalu",
        "GORBALU": "Gorabalu",
        "RASI": "Rashi",
        "RASHI": "Rashi",
        "RASHI IDI": "Rashi",
        "SARAK": "Saraku",
    }

    df["variety_clean"] = (
        df["VARIETY"]
        .astype(str)
        .str.strip()
        .str.upper()
        .map(variety_map)
    )

    # Preserve original variety where no mapping is needed.
    unmapped = df["variety_clean"].isna()
    df.loc[unmapped, "variety_clean"] = (
        df.loc[unmapped, "VARIETY"].astype(str).str.strip()
    )

    # Standardise grade names.
    grade_map = {
        "HALE": "Old",
        "HOSA": "New",
    }

    df["grade_clean"] = (
        df["GRADE"]
        .astype(str)
        .str.strip()
        .str.upper()
        .map(grade_map)
    )

    unmapped_grade = df["grade_clean"].isna()
    df.loc[unmapped_grade, "grade_clean"] = (
        df.loc[unmapped_grade, "GRADE"].astype(str).str.strip()
    )

    # Apply validated rate correction, excluding pending exceptions.
    df["is_pending_rate_exception"] = (
        df["source_row_id"].isin(exceptions)
    )

    df["rate_clean"] = df["rate_original_numeric"]

    rate_conversion_mask = (
        (df["rate_original_numeric"] < 1000)
        & (~df["is_pending_rate_exception"])
        & df["rate_original_numeric"].notna()
    )

    df.loc[rate_conversion_mask, "rate_clean"] = (
        df.loc[rate_conversion_mask, "rate_original_numeric"] * 100
    )

    df["rate_conversion_applied"] = rate_conversion_mask

    # Calculate rate from original transaction amount and converted quantity.
    df["calculated_rate_per_qtl"] = (
        df["amount_numeric"] / df["qty_qtl"]
    )

    # Determine whether any standardisation or conversion occurred.
    df["correction_notes"] = ""

    def add_note(mask, note):
        df.loc[mask, "correction_notes"] = (
            df.loc[mask, "correction_notes"].apply(
                lambda old: f"{old}; {note}".strip("; ")
            )
        )

    add_note(
        df["unit_clean"] != "QTL",
        "quantity converted to Qtl"
    )
    add_note(
        df["rate_conversion_applied"],
        "rate multiplied by 100"
    )
    add_note(
        df["variety_clean"].astype(str).str.upper()
        != df["VARIETY"].astype(str).str.strip().str.upper(),
        "variety standardised"
    )
    add_note(
        df["grade_clean"].astype(str).str.upper()
        != df["GRADE"].astype(str).str.strip().str.upper(),
        "grade standardised"
    )
    add_note(
        df["ADVANCE_ADJ"].isna()
        | (df["ADVANCE_ADJ"].astype(str).str.strip() == "")
        | df["ADVANCE_ADJ"].astype(str).str.contains(",", regex=False),
        "advance value cleaned"
    )

    # Keep unresolved rate exceptions visible and unmodified.
    df["review_status"] = "not required"
    df.loc[
        df["is_pending_rate_exception"], "review_status"
    ] = "pending client clarification"

    # Do not assign final raw statuses yet.
    df["proposed_status"] = "loaded"
    df.loc[
        df["correction_notes"].str.len() > 0,
        "proposed_status"
    ] = "loaded with correction"

    df.loc[
        df["is_pending_rate_exception"],
        "proposed_status"
    ] = "pending review"

    # Save the cleaned working table.
    con.register("cleaned_df", df)

    con.execute("""
        CREATE OR REPLACE TABLE cleaned_december_records AS
        SELECT * FROM cleaned_df
    """)

    con.unregister("cleaned_df")

    # Validation summary.
    total = con.execute("""
        SELECT COUNT(*) FROM cleaned_december_records
    """).fetchone()[0]

    print("\n1. ROW COUNT")
    print("Cleaned rows:", total)
    print("Expected rows:", 390)

    print("\n2. PROPOSED STATUS COUNTS")
    print(df["proposed_status"].value_counts().to_string())

    print("\n3. CORRECTION COUNTS")
    print("Quantity converted to Qtl:",
          (df["unit_clean"] != "QTL").sum())
    print("Rate multiplied by 100:",
          int(df["rate_conversion_applied"].sum()))
    print("Variety standardised:",
          (
              df["variety_clean"].astype(str).str.upper()
              != df["VARIETY"].astype(str).str.strip().str.upper()
          ).sum())
    print("Grade standardised:",
          (
              df["grade_clean"].astype(str).str.upper()
              != df["GRADE"].astype(str).str.strip().str.upper()
          ).sum())
    print("Advance cleaned:",
          df["correction_notes"].str.contains(
              "advance value cleaned", regex=False
          ).sum())

    print("\n4. PENDING RATE EXCEPTIONS")
    print("Pending exceptions:",
          int(df["is_pending_rate_exception"].sum()))

    print("\n5. DATA QUALITY CHECKS")
    print("Missing converted quantities:", df["qty_qtl"].isna().sum())
    print("Missing cleaned rates:", df["rate_clean"].isna().sum())
    print("Missing amounts:", df["amount_numeric"].isna().sum())
    print("Missing calculated rates:",
          df["calculated_rate_per_qtl"].isna().sum())

    print("\n6. DATABASE TABLE CHECK")
    print(con.execute("""
        SELECT COUNT(*) AS total_rows
        FROM cleaned_december_records
    """).fetchdf().to_string(index=False))

    print("\nCLEANED TABLE CREATED.")
    print("Original raw_table was not updated.")
    print("No personal name or mobile columns were included.")

finally:
    con.close()
