import argparse
from pathlib import Path

import duckdb

parser = argparse.ArgumentParser()
parser.add_argument("csv_folder", type=Path)
args = parser.parse_args()

months = ["2025_12"] + [f"2026_{month:02d}" for month in range(1, 12)]
files = [args.csv_folder / f"TVAG_areca_{month}.csv" for month in months]

missing = [file.name for file in files if not file.is_file()]
if missing:
    raise SystemExit(f"Missing files: {', '.join(missing)}")

with duckdb.connect(":memory:") as connection:
    connection.execute(
        """
        CREATE TEMP TABLE monthly_raw AS
        SELECT *, CAST(? AS VARCHAR) AS source_file
        FROM read_csv(?, header = true, all_varchar = true)
        """,
        [files[0].name, str(files[0])],
    )

    for file in files[1:]:
        connection.execute(
            """
            INSERT INTO monthly_raw
            SELECT *, CAST(? AS VARCHAR) AS source_file
            FROM read_csv(?, header = true, all_varchar = true)
            """,
            [file.name, str(file)],
        )

    counts = connection.execute(
        """
        SELECT source_file, COUNT(*)
        FROM monthly_raw
        GROUP BY source_file
        ORDER BY source_file
        """
    ).fetchall()

    for filename, row_count in counts:
        print(f"{filename}: {row_count} rows")

    print(f"Files loaded: {len(counts)}")
    print(f"Total rows loaded: {sum(count for _, count in counts)}")

    unit_counts = connection.execute(
        """
        SELECT COALESCE(NULLIF(UPPER(TRIM(UNIT)), ''), '(BLANK)') AS unit,
               COUNT(*) AS row_count
        FROM monthly_raw
        GROUP BY 1
        ORDER BY 1
        """
    ).fetchall()

    print("\nQuantity units:")
    for unit, row_count in unit_counts:
        print(f"{unit}: {row_count} rows")

    quantity_checks = connection.execute(
        """
        WITH quantities AS (
            SELECT
                UPPER(TRIM(UNIT)) AS unit,
                TRY_CAST(TRIM(QTY) AS DECIMAL(18, 6)) AS qty
            FROM monthly_raw
        ),
        converted AS (
            SELECT
                unit,
                CASE unit
                    WHEN 'BAG' THEN qty * 0.65
                    WHEN 'KG' THEN qty * 0.01
                    WHEN 'QTL' THEN qty
                END AS qty_qtl
            FROM quantities
        )
        SELECT unit, COUNT(qty_qtl), COUNT(*) - COUNT(qty_qtl)
        FROM converted
        GROUP BY unit
        ORDER BY unit
        """
    ).fetchall()

    print("\nQuantity conversion check:")
    for unit, converted_count, review_count in quantity_checks:
        print(f"{unit}: {converted_count} converted, {review_count} to review")