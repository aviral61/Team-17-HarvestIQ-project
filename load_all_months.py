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
    