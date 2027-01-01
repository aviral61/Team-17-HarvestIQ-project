from pathlib import Path

import pandas as pd

from pipeline.validate import (
    TEST_KEYWORDS,
    parse_flexible_date,
    validate_file
)


def test_parse_flexible_date_iso_and_ddmmyyyy():
    s = pd.Series([
        "2025-12-05",
        "05-12-2025",
        "2026-02-30"
    ])

    parsed = parse_flexible_date(s)

    assert parsed.iloc[0] == pd.Timestamp("2025-12-05")
    assert parsed.iloc[1] == pd.Timestamp("2025-12-05")
    assert pd.isna(parsed.iloc[2])


def test_keywords_detection():
    assert bool(TEST_KEYWORDS.search("Demo entry"))
    assert bool(TEST_KEYWORDS.search("test entry"))
    assert not bool(TEST_KEYWORDS.search("Rashi"))


def test_validate_dec_2025_file():
    csv_path = Path("data/raw/TVAG_areca_2025_12.csv")

    if csv_path.exists():
        validate_file(str(csv_path))
