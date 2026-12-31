
from pathlib import Path
import duckdb

DB_FILE = (
    Path(__file__).resolve().parent
    / "clean"
    / "harvestiq_reconciliation.duckdb"
)

con = duckdb.connect(str(DB_FILE))

try:
    print("\nHARVESTIQ - FINAL ROW STATUS RECONCILIATION")
    print("=" * 70)

    # --------------------------------------------------
    # 1. CHECK THAT REQUIRED TABLES EXIST
    # --------------------------------------------------
    tables = con.execute("""
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'main'
    """).fetchdf()["table_name"].tolist()

    required = [
        "raw_table",
        "cleaned_december_records",
        "set_aside_records",
        "rate_exception_register"
    ]

    missing = [name for name in required if name not in tables]

    if missing:
        raise RuntimeError(f"Missing required tables: {missing}")

    raw_count = con.execute(
        "SELECT COUNT(*) FROM raw_table"
    ).fetchone()[0]

    clean_count = con.execute(
        "SELECT COUNT(*) FROM cleaned_december_records"
    ).fetchone()[0]

    set_aside_count = con.execute(
        "SELECT COUNT(*) FROM set_aside_records"
    ).fetchone()[0]

    pending_count = con.execute("""
        SELECT COUNT(*)
        FROM rate_exception_register
        WHERE review_status = 'pending'
    """).fetchone()[0]

    print("\n1. PRE-FINALISATION COUNTS")
    print("Raw rows:", raw_count)
    print("Cleaned rows:", clean_count)
    print("Set-aside rows:", set_aside_count)
    print("Pending rate exceptions:", pending_count)

    if raw_count != 396:
        raise RuntimeError("Expected exactly 396 raw rows.")

    if clean_count != 390:
        raise RuntimeError("Expected exactly 390 cleaned rows.")

    if set_aside_count != 6:
        raise RuntimeError("Expected exactly 6 set-aside rows.")

    if pending_count != 4:
        raise RuntimeError("Expected exactly 4 pending rate exceptions.")

    # --------------------------------------------------
    # 2. CHECK SET-ASIDE REASONS
    # --------------------------------------------------
    missing_reasons = con.execute("""
        SELECT COUNT(*)
        FROM set_aside_records
        WHERE reason IS NULL OR TRIM(reason) = ''
    """).fetchone()[0]

    if missing_reasons != 0:
        raise RuntimeError(
            f"{missing_reasons} set-aside rows have no written reason."
        )

    # --------------------------------------------------
    # 3. CHECK THAT ALL FOUR EXCEPTIONS HAVE OTHER
    #    DOCUMENTED CLEANING OPERATIONS
    # --------------------------------------------------
    pending_without_notes = con.execute("""
        SELECT COUNT(*)
        FROM cleaned_december_records
        WHERE is_pending_rate_exception = TRUE
          AND (
              correction_notes IS NULL
              OR TRIM(correction_notes) = ''
          )
    """).fetchone()[0]

    if pending_without_notes != 0:
        raise RuntimeError(
            "At least one pending rate exception has no other "
            "documented cleaning operation. Review before finalising."
        )

    # --------------------------------------------------
    # 4. CHECK THAT CLEANED AND SET-ASIDE ROWS DO NOT
    #    OVERLAP AND COVER ALL RAW ROWS
    # --------------------------------------------------
    overlap = con.execute("""
        SELECT COUNT(*)
        FROM cleaned_december_records c
        INNER JOIN set_aside_records s
            ON c.source_row_id = s.source_row_id
    """).fetchone()[0]

    uncovered = con.execute("""
        SELECT COUNT(*)
        FROM raw_table r
        WHERE NOT EXISTS (
            SELECT 1
            FROM cleaned_december_records c
            WHERE c.source_row_id = r.rowid
        )
        AND NOT EXISTS (
            SELECT 1
            FROM set_aside_records s
            WHERE s.source_row_id = r.rowid
        )
    """).fetchone()[0]

    if overlap != 0:
        raise RuntimeError("Some rows appear in both cleaned and set-aside.")

    if uncovered != 0:
        raise RuntimeError(
            f"{uncovered} raw rows are not covered by either table."
        )

    print("\n2. COVERAGE CHECK PASSED")
    print("Overlap:", overlap)
    print("Uncovered raw rows:", uncovered)

    # --------------------------------------------------
    # 5. ASSIGN FINAL THREE STATUSES
    # --------------------------------------------------
    print("\n3. ASSIGNING FINAL STATUSES...")

    con.execute("BEGIN TRANSACTION")

    try:
        con.execute("""
            UPDATE raw_table AS r
            SET status = CASE
                WHEN EXISTS (
                    SELECT 1
                    FROM set_aside_records s
                    WHERE s.source_row_id = r.rowid
                )
                THEN 'set aside'

                ELSE (
                    SELECT
                        CASE
                            WHEN c.proposed_status = 'pending review'
                            THEN 'loaded with correction'
                            ELSE c.proposed_status
                        END
                    FROM cleaned_december_records c
                    WHERE c.source_row_id = r.rowid
                )
            END
        """)

        # --------------------------------------------------
        # 6. FINAL STATUS CHECKS
        # --------------------------------------------------
        status_counts = con.execute("""
            SELECT
                status,
                COUNT(*) AS row_count
            FROM raw_table
            GROUP BY status
            ORDER BY status
        """).fetchdf()

        blank_count = con.execute("""
            SELECT COUNT(*)
            FROM raw_table
            WHERE status IS NULL OR TRIM(status) = ''
        """).fetchone()[0]

        invalid_count = con.execute("""
            SELECT COUNT(*)
            FROM raw_table
            WHERE status NOT IN (
                'loaded',
                'loaded with correction',
                'set aside'
            )
            OR status IS NULL
        """).fetchone()[0]

        final_total = sum(status_counts["row_count"].tolist())

        final_set_aside = con.execute("""
            SELECT COUNT(*)
            FROM raw_table
            WHERE status = 'set aside'
        """).fetchone()[0]

        if blank_count != 0:
            raise RuntimeError("Blank statuses remain.")

        if invalid_count != 0:
            raise RuntimeError("Invalid status labels found.")

        if final_total != 396:
            raise RuntimeError("Final status total is not 396.")

        if final_set_aside != set_aside_count:
            raise RuntimeError("Set-aside count does not match its table.")

        # Confirm each set-aside row has the correct status.
        bad_set_aside_mapping = con.execute("""
            SELECT COUNT(*)
            FROM set_aside_records s
            INNER JOIN raw_table r
                ON s.source_row_id = r.rowid
            WHERE r.status <> 'set aside'
        """).fetchone()[0]

        if bad_set_aside_mapping != 0:
            raise RuntimeError("Set-aside status mapping failed.")

        con.execute("COMMIT")

    except Exception:
        con.execute("ROLLBACK")
        raise

    # --------------------------------------------------
    # 7. FINAL REPORT
    # --------------------------------------------------
    print("\n4. FINAL STATUS COUNTS")
    print(status_counts.to_string(index=False))

    print("\n5. FINAL RECONCILIATION")
    print("Total raw rows:", final_total)
    print("Blank statuses:", blank_count)
    print("Invalid statuses:", invalid_count)
    print("Set-aside table rows:", set_aside_count)
    print("Set-aside mapping errors:", bad_set_aside_mapping)

    print("\n6. FOUR RATE EXCEPTIONS")
    
    print(con.execute("""
        SELECT
            c.source_row_id,
            c.TXN_NO,
            c.PARTY_CODE,
            c.RATE,
            c.rate_clean,
            e.review_status
        FROM cleaned_december_records c
        INNER JOIN rate_exception_register e
            ON c.source_row_id = e.source_row_id
        ORDER BY c.source_row_id
    """).fetchdf().to_string(index=False))


    print("\nFINALISATION SUCCESSFUL.")
    print("All 396 rows have exactly one permitted status.")
    print("Original RATE and AMOUNT values were not overwritten.")
    print("Four rate exceptions remain recorded as pending.")
    print("Original raw transaction columns were preserved.")

finally:
    con.close()
