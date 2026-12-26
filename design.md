# HarvestIQ Phase 1 — Project Design Document

**Project:** Arecanut Procurement and Tender Analytics (`HarvestIQ`, Release 1.0)  
**Client:** Tunga Valley Areca Growers' Cooperative Society Ltd., Shivamogga  
**Reference Documents:** `TungaAreca-BRD-v1.0.pdf` (`LV/DEL/BRD/2026-253`), `PUBLIC_MARKET_DATA_GUIDE.pdf` (`LV/DEL/NOTE/2026-151`), `TungaAreca_report_formats.pdf`  
**Client Contact:** Shwetha Hegde (Chief Executive) — via Team Workspace  
**Status:** Submitted for Day 7 Written Approval (build paused past first data slice until approved)

---

## 1. Data Flow
1. **Input files:** Load the 12 monthly client ledger CSVs (`TVAG_areca_2025_12.csv` to `TVAG_areca_2026_11.csv`, 3,578 raw rows total) as received without manual editing, plus daily wholesale prices and arrivals for arecanut at **Shivamogga** and **Sagar** APMCs (Dec 2025–Nov 2026) from Agmarknet / CEDA / `data.gov.in`.
2. **Cleaning steps:** Drop PII (`PARTY_NAME`, `MOBILE`) immediately at ingest; standardize dates, transaction types, varieties, and crop grades; convert all quantities to quintals (`1 bag = 65 kg`) and rates `< 1,000` to per-quintal; strip commas from `ADVANCE_ADJ`; and quarantine exact duplicates and test rows with explicit reasons.
3. **Output tables:** Write clean, documented SQL/DuckDB tables over Parquet (`fact_member_supplies`, `fact_tender_sales`, `fact_public_prices`, `dim_party`, `dim_variety`, `dim_calendar`) alongside `quarantined_rows` and monthly reconciliation logs (`raw = loaded + quarantined`).

---

## 2. Cleaning & Standardization Rules
Every raw column in the 12 monthly CSVs is processed deterministically by code (`pipeline/ingest.py` → `pipeline/clean.py`):

| Raw Column | Observed Issues | Standardization & Handling Rule |
| :--- | :--- | :--- |
| `PARTY_NAME`, `MOBILE` | Personal data (PII) | **Dropped immediately at ingest.** Farmers and buyers appear only as de-identified codes (`PARTY_CODE`, `MEMBER_NO`) in all tables, logs, outputs, and Git. |
| `TXN_DATE`, `PAY_DATE` | Multiple date formats (`DD-MM-YYYY`, `DD-Mon-YY`, `YYYY-MM-DD`, `DD/MM/YY`) | Parse to ISO `DATE` (`YYYY-MM-DD`). Invalid calendar dates (e.g., `2026-02-30`) are flagged/quarantined with reason. |
| `TYPE` | `Purchase`, `Kharidi`, `Member supply` vs. `SALE`, `Sale`, `Tender Sale` | Map to two canonical transaction classes: `PROCUREMENT` (`fact_member_supplies`) and `TENDER_SALE` (`fact_tender_sales`). |
| `VARIETY` | `Rashi`, `RASHI`, `Rasi`, `Rashi Idi`; `Bette`, `Betta`; `Saraku`, `Sarak`; `Gorabalu`, `Gora`, `Gorbalu` | Map to canonical varieties (`RASHI`, `BETTE`, `SARAKU`, `GORABALU`) in `dim_variety`, preserving raw string in staging audit if needed. |
| `GRADE` | `New`, `Hosa`, `Current` vs. `Old`, `Hale`, `Previous year` | Map to `NEW_CROP` or `OLD_CROP`. |
| `QTY`, `UNIT` | Mixed units: `Qtl`, `Kg`, `Bag` | Convert all quantities to **quintals (`qty_qtl`)**: `Qtl × 1.0`, `Kg ÷ 100.0`, `Bag × 0.65` (**1 bag = 65 kg**). |
| `RATE` | Per-quintal (`~30,000–60,000`) or per-kg (`< 1,000`) unmarked | If `RATE < 1,000`, treat as per-kg and multiply by `100` to obtain `rate_per_qtl`. |
| `ADVANCE_ADJ` | Numeric strings with commas (e.g., `10,000`), blanks | Strip commas, cast to decimal (`0.00` when blank), and keep separate from `RATE` / `AMOUNT` so true rate is preserved. |
| `MEMBER_NO` | `M` + digits, `NM` (non-member), or blank | Standardize `member_status` (`MEMBER`, `NM`, `UNKNOWN`). Non-members (`NM`) are kept separate in reporting. |
| Duplicate & Test Rows | Exact duplicate transactions and test entries (`Demo`, `test entry`) | Set aside in `quarantined_rows` with `quarantine_reason` (`EXACT_DUPLICATE`, `TEST_RECORD`, etc.) and `source_file`. |

---

## 3. Public Market Data Integration
* **Sources:** Primary yearly download from **CEDA Agri Market Data** (`agmarknet.ceda.ashoka.edu.in`) or **Agmarknet** (`agmarknet.gov.in`), cross-checked or gap-filled with **Open Government Data** (`data.gov.in` — *Variety-wise Daily Market Prices Data of Commodity*).
* **Scope:** Arecanut daily wholesale prices (`min_price`, `max_price`, `modal_price` in INR/quintal) and arrivals for **Shivamogga** and **Sagar** APMCs from **1 December 2025 to 30 November 2026**.
* **Provenance & Missing Days:** Raw files are stored unaltered with download date in filename; source URL, download timestamp, market-name mapping, and missing market days (holidays, strikes, gaps) are logged explicitly—never silently forward-filled.

---

## 4. Tables (DuckDB over Parquet)
All warehouse tables are built from documented SQL (`sql/`) with `source_file` lineage:

1. **`fact_member_supplies`**: Clean procurement transactions (`txn_no`, `txn_date`, `pay_date`, `party_code`, `member_no`, `member_status`, `market_branch`, `variety_id`, `grade`, `qty_qtl`, `rate_per_qtl`, `amount`, `advance_adj`, `true_rate_paid`, `days_to_pay`, `source_file`).
2. **`fact_tender_sales`**: Clean weekly/daily tender sales (`txn_no`, `txn_date`, `pay_date`, `buyer_code`, `market_channel`, `variety_id`, `grade`, `qty_qtl`, `rate_per_qtl`, `amount`, `tender_week_start`, `source_file`).
3. **`fact_public_prices`**: Daily Shivamogga and Sagar APMC prices (`price_date`, `apmc_market`, `variety`, `grade`, `min_price`, `modal_price`, `max_price`, `arrivals_qtl`, `data_source`, `download_date`).
4. **`dim_party`**: De-identified supplier and buyer lookup (`party_code`, `member_no`, `member_status`, `village`, `party_type`). **Zero PII (`PARTY_NAME` and `MOBILE` excluded).**
5. **`dim_variety`**: Canonical arecanut variety and grade mapping (`variety_id`, `canonical_variety`, `canonical_grade`).
6. **`dim_calendar`**: Date dimension mapping every calendar date to its **Thursday–Wednesday** tender week (`tender_week_id`, `tender_week_start`, `tender_week_end`).
7. **`quarantined_rows`**: All excluded rows (`EXACT_DUPLICATE`, `TEST_RECORD`, invalid dates/numbers) with `quarantine_reason` and `source_file`.

---

## 5. Measures (Single Source of Truth in `metrics/`)
Every measure is defined once and reused identically across SQL, `pytest`, the Streamlit dashboard, and the findings report:

1. **Standardized Quantity (`qty_qtl`)**: `1 bag = 65 kg` (`0.65` qtl); `1 kg = 0.01` qtl; `1 qtl = 1.0` qtl.
2. **True Rate Paid (`true_rate_paid`)**: Rate per quintal before `ADVANCE_ADJ` deduction (`amount / qty_qtl`, with rates `< 1,000` normalized to per-quintal).
3. **Member Rate vs. Shivamogga APMC**: `true_rate_paid - apmc_benchmark_price` on the same day and variety. For `OLD_CROP`, compare against published APMC old-crop price if available, otherwise **`modal_price * 1.08`** (`+8%` rule).
4. **Non-Member (`NM`) Separation**: `NM` supplies are segmented and displayed separately from `MEMBER` supplies in all comparisons.
5. **Tender Price vs. APMC (Thursday–Wednesday Week)**: Weekly volume-weighted average tender sale rate compared against the Shivamogga APMC weekly modal price for the same Thursday–Wednesday tender week and variety.
6. **Tender Margin (4-Week Rolling)**: `tender_sale_rate - avg_member_rate_paid_prev_4_weeks` for the same variety.
7. **Days to Pay**: `pay_date - txn_date` (in calendar days) per procurement transaction.
8. **Branch Supply & 50%+ Drop Flag**: Annual/period supply (`qty_qtl`) by `market_branch` and `party_code`, flagging members whose supply dropped by **50% or more** compared to the prior period.

---

## 6. Checks & Measurable Targets
* **Column & Fail-Fast Checks (`pandera`):** Executed automatically on every pipeline run (`pipeline/validate.py`). Any schema mismatch, `qty_qtl <= 0`, `rate_per_qtl <= 0`, invalid unit, or unparseable critical field halts the run with a clear error message.
* **Row Reconciliation Invariant:** Every monthly run asserts `raw_input_rows == loaded_clean_rows + quarantined_rows` and writes a monthly reconciliation log.
* **Public Market Data Checks:** Assert `0 < min_price <= modal_price <= max_price`, non-negative arrivals, rupees-per-quintal units, and one row per `(apmc_market, variety, grade, price_date)`.
* **PII Guard (`pytest` + GitHub Actions CI):** Automated tests on every pull request verify that `PARTY_NAME`, `MOBILE`, phone-number patterns, and raw CSV files never appear in DuckDB/Parquet outputs, logs, dashboard exports, or Git.
* **Idempotency & Reproducibility:** One command (`Makefile` / single CLI entry point) rebuilds all tables, metrics, and checks from raw files on a clean machine; running twice produces identical row counts.
* **Dashboard Performance & Usability:** Streamlit app loads in **< 5 seconds** on a standard laptop and renders cleanly on mobile screens and boardroom projectors.

---

## 7. Open Points for Client Confirmation
| No. | Open Point | Owner | Due |
| :--- | :--- | :--- | :--- |
| 1 | Confirm whether **Saraku** and **Gorabalu** should be compared against APMC prices given thin public market coverage. | Shwetha Hegde | Day 5 |
| 2 | Confirm handling of rows that have `ADVANCE_ADJ` recorded but zero or missing supply quantity. | Krishna Bhat | Before loading |
| 3 | Confirm whether **Chali** rows in `REMARKS` should be tracked as a separate variety or kept as a remark/attribute. | Nagaraj Naik | Day 5 |

---

## 8. Risks & Mitigations
| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| **Thin public data for Saraku & Gorabalu** | Cannot reliably benchmark daily rates against Shivamogga APMC if market quotes are sparse. | Flag low-coverage varieties explicitly in the dashboard/report and confirm comparison scope with Shwetha Hegde (Open Point #1). |
| **Missing APMC market days** (holidays, strikes, portal gaps) | Daily rate comparisons fail or distort averages if gaps are silently forward-filled. | Never silently fill missing days; log every missing date per market and report any fallback rule transparently in the Data Quality Note. |
| **Source portal downtime or unit mismatches** (CEDA lag / tonnes vs. quintals) | Incomplete recent weeks or 10x arrival errors. | Use CEDA as primary historical source and Agmarknet/`data.gov.in` to fill recent weeks/cross-check; verify arrival units before loading. |
| **Dirty/invalid client ledger rows** (48 duplicates, 27 test rows, 7 invalid Feb dates, 1,213 `<1,000` per-kg rates, 529 commas in `ADVANCE_ADJ`) | Distorted rates or failed pipeline runs. | Apply deterministic code rules, quarantine invalid/test rows with reasons, and enforce `raw == loaded + quarantined` reconciliation on every run. |
| **PII exposure in outputs or Git** (`PARTY_NAME`, `MOBILE`) | Privacy breach and non-compliance. | Drop PII immediately at ingest; use only `PARTY_CODE`/`MEMBER_NO` downstream and block PII in CI (`pytest`). |
| **Unclarified business edge cases** (`Chali` in `REMARKS`, `ADVANCE_ADJ` handling, 50% drop periods) | Rework after implementation. | Pause build past the December first slice until Shwetha Hegde approves the design and confirms the open points. |

---

## 9. Approval & Sign-Off (Day 7 Gate)
*Build work beyond the first data slice is paused until written approval is received from the client contact in the Team Workspace.*

| Role | Name | Decision | Date |
| :--- | :--- | :--- | :--- |
| **Client (CEO)** | Shwetha Hegde | Pending Written Approval | Sent: `2026-12-24` |
| **Project Team** | Ramu Patro / Team | Submitted for Review | `2026-12-24` |
