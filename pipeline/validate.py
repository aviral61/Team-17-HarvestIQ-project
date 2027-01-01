from pathlib import Path
import re
import sys
import pandas as pd
import pandera.pandas as pa 
from pandera.pandas import Column, Check, DataFrameSchema

ALLOWED_TYPES = {"Purchase", "Kharidi", "Member supply", "Sale", "Tender Sale", "SALE"}

ALLOWED_VARIETIES = {
    "Rashi", "Rasi", "RASHI", "Rashi Idi", "Bette", "Betta",
    "Saraku", "Sarak", "Gorabalu", "Gorbalu", "Gora",
}

ALLOWED_GRADES = {"New", "Hosa", "Old", "Hale", "Current", "Previous year"}
ALLOWED_UNITS = {"Qtl", "Kg", "Bag"}

TEST_KEYWORDS = re.compile(r'\b(?:demo|test|test entry|sample|dummy)\b', re.IGNORECASE)
PII_COLUMNS = ["PARTY_NAME", "MOBILE"]


def parse_flexible_date(series: pd.Series) -> pd.Series:
    """Parse ISO (YYYY-MM-DD) first, then DD-MM-YYYY and DD/MM/YY formats safely."""

    s = series.astype("string").str.strip()

    iso_mask = s.str.match(r"^\d{4}-\d{2}-\d{2}$", na=False)

    out = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")

    if iso_mask.any():
        out.loc[iso_mask] = pd.to_datetime(
            s.loc[iso_mask],
            format="%Y-%m-%d",
            errors="coerce"
        )

    if (~iso_mask).any():
        out.loc[~iso_mask] = pd.to_datetime(
            s.loc[~iso_mask],
            format="mixed",
            dayfirst=True,
            errors="coerce"
        )

    return out


def clean_advance_adj(series: pd.Series) -> pd.Series:
    """Remove commas from ADVANCE_ADJ and convert blanks to 0.0."""
    cleaned = series.fillna("0").astype(str).str.replace(",", "", regex=False).str.strip()
    cleaned = cleaned.replace("", "0")
    return pd.to_numeric(cleaned, errors="coerce")


def detect_and_quarantine(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Separate exact duplicates, test rows, and advance-only rows.
    Returns (clean_df, quarantine_df_without_PII).
    """
    work = df.copy()
    reasons = pd.Series("", index=work.index, dtype="object")

    # 1. Exact duplicates
    dup_mask = work.duplicated(keep="first")
    reasons = reasons.mask(dup_mask, "exact duplicate")

    # 2. Test rows (Demo, test entry, sample, dummy in any column)
    test_mask = work.apply(
        lambda col: col.astype(str).str.contains(TEST_KEYWORDS, na=False)
    ).any(axis=1)
    reasons = reasons.mask(test_mask & (reasons == ""), "test row")

    # 3. Advance-only rows (QTY <= 0 or missing while ADVANCE_ADJ > 0)
    qty_num = pd.to_numeric(work["QTY"], errors="coerce").fillna(0)
    adv_num = clean_advance_adj(work["ADVANCE_ADJ"]).fillna(0)
    adv_only_mask = (qty_num <= 0) & (adv_num > 0)
    reasons = reasons.mask(adv_only_mask & (reasons == ""), "advance only")

    quarantine_mask = reasons != ""
    quarantine_df = work.loc[quarantine_mask].copy()
    quarantine_df["reason"] = reasons.loc[quarantine_mask]

    # Strip PII before saving quarantine list
    quarantine_df = quarantine_df.drop(
        columns=[c for c in PII_COLUMNS if c in quarantine_df.columns]
    )

    clean_df = work.loc[~quarantine_mask].copy()

    return clean_df, quarantine_df


def build_column_schemas() -> dict[str, Column]:
    """One or more Pandera checks for every single one of the 18 columns."""
    return {
        "TXN_NO": Column(str, checks=Check.str_matches(r"^TV\d+$"), nullable=False),

        "TXN_DATE": Column(
            str,
            checks=Check(
                lambda s: parse_flexible_date(s).between("2025-12-01", "2026-11-30"),
                error="TXN_DATE has invalid or out-of-range dates",
            ),
            nullable=False,
        ),

        "TYPE": Column(str, checks=Check.isin(ALLOWED_TYPES), nullable=False),

        "PARTY_CODE": Column(
            str,
            checks=Check.str_matches(r"^[FB]\d+$"),
            nullable=True,
        ),

        "PARTY_NAME": Column(
            str,
            checks=Check.str_length(min_value=1),
            nullable=False,
        ),

        "MOBILE": Column(
            str,
            checks=Check.str_matches(r"^\d{10}$"),
            nullable=True,
            coerce=True,
        ),

        "VILLAGE": Column(
            str,
            checks=Check.str_length(min_value=1),
            nullable=True,
        ),

        "VARIETY": Column(str, checks=Check.isin(ALLOWED_VARIETIES), nullable=False),

        "GRADE": Column(str, checks=Check.isin(ALLOWED_GRADES), nullable=False),

        "QTY": Column(float, checks=Check.gt(0), nullable=False, coerce=True),

        "UNIT": Column(str, checks=Check.isin(ALLOWED_UNITS), nullable=False),

        "RATE": Column(float, checks=Check.gt(0), nullable=False, coerce=True),

        "AMOUNT": Column(float, checks=Check.ge(0), nullable=False, coerce=True),

        "MARKET": Column(
            str,
            checks=Check.str_length(min_value=1),
            nullable=True,
        ),

        "PAY_DATE": Column(
            str,
            checks=Check(
                lambda s: s.isna() | parse_flexible_date(s).notna(),
                error="PAY_DATE has unparseable calendar dates",
            ),
            nullable=True,
        ),

        "REMARKS": Column(
            str,
            checks=Check.str_length(min_value=1),
            nullable=True,
        ),

        "MEMBER_NO": Column(
            str,
            checks=Check.str_matches(r"^(M\d+|NM)$"),
            nullable=True,
        ),

        "ADVANCE_ADJ": Column(
            str,
            checks=Check(
                lambda s: clean_advance_adj(s).ge(0).fillna(False),
                error="ADVANCE_ADJ must be numeric >= 0 after removing commas",
            ),
            nullable=True,
        ),
    }


def validate_per_column(df: pd.DataFrame) -> bool:
    """Run validation on every column and print PASS / FAIL for each."""
    col_schemas = build_column_schemas()
    all_passed = True

    print("\n=== Column Validation Results ===")

    for col_name, col_rule in col_schemas.items():

        if col_name not in df.columns:
            print(f" [FAIL] {col_name}: Missing column in file")
            all_passed = False
            continue

        single_schema = DataFrameSchema({col_name: col_rule})

        try:
            single_schema.validate(df[[col_name]], lazy=True)
            print(f" [PASS] {col_name}")

        except pa.errors.SchemaErrors as err:
            print(f" [FAIL] {col_name}: {err.failure_cases.head(3).to_dict('records')}")
            all_passed = False

    return all_passed


def validate_file(
    csv_path: str | Path,
    quarantine_out: str | Path = "data/clean/quarantine_duplicates_test_rows.csv",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Load CSV, quarantine duplicates/test rows, validate all 18 columns,
    and reconcile counts.
    """
    raw_df = pd.read_csv(csv_path, dtype=str, keep_default_na=True)

    raw_count = len(raw_df)

    clean_df, quarantine_df = detect_and_quarantine(raw_df)

    clean_count = len(clean_df)
    quarantine_count = len(quarantine_df)

    # Save quarantine file (no PII)
    q_path = Path(quarantine_out)
    q_path.parent.mkdir(parents=True, exist_ok=True)
    quarantine_df.to_csv(q_path, index=False)

    print(f"Loaded file: {csv_path}")
    print(
        f"Reconciliation: raw={raw_count} | "
        f"clean={clean_count} | quarantined={quarantine_count}"
    )

    assert raw_count == clean_count + quarantine_count, "Row reconciliation mismatch!"

    passed = validate_per_column(clean_df)

    if not passed:
        raise ValueError("Validation failed on one or more columns. See [FAIL] details above.")

    print("\nAll 18 columns PASSED validation!")

    return clean_df, quarantine_df


if __name__ == "__main__":
    target = (
        sys.argv[1]
        if len(sys.argv) > 1
        else "data/raw/TVAG_areca_2025_12.csv"
    )

    validate_file(target)
