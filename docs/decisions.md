```
# HarvestIQ – Decision Log

## 2026-12-27 — Client Design Review Confirmations (Shwetha Hegde)
1. **Pre-Advance Rate Comparison:** All cooperative purchase rate comparisons use `AMOUNT` recorded before advance deduction (`true_rate_paid = amount / qty_qtl`). No rate is ever compared after advance adjustment.
2. **Blank `ADVANCE_ADJ` Handling:** Blank `ADVANCE_ADJ` cells are recorded as `0.00` (zero), never treated as unknown.
3. **Advance-Only Rows:** Rows containing an advance adjustment but zero/missing supply quantity are set aside in `quarantined_rows` with reason `"advance only"`.
4. **Chali Mapping:** `Chali` in `REMARKS` is standardized to `RASHI` for analytical reporting while preserving raw source values.
5. **Saraku &amp; Gorabalu Market Coverage:** Market comparisons are performed only when the relevant APMC has at least 10 distinct days of valid prices in the calendar month; otherwise the comparison is marked `"no market data"` (no interpolation).
6. **Public APMC Market Data Sources:** Daily Shivamogga and Sagar APMC prices and arrivals (Dec 2025 – Nov 2026) are sourced from **Agmarknet** (`https://agmarknet.gov.in`), **CEDA Agri Market Data** (`https://agmarknet.ceda.ashoka.edu.in`), and **Open Government Data** (`https://data.gov.in`).
7. **50%+ Member Supply-Drop Comparison &amp; Zero-Supply Rules:**
   - **Periods:** Because Phase 1 covers a single 12-month window (`Dec 2025 – Nov 2026`) without prior-year data, the flag compares **H1 (`Dec 2025 – May 2026`)** vs. **H2 (`Jun 2026 – Nov 2026`)**.
   - **`H1 &gt; 0` and `H2 = 0`:** Treated as a **100% supply drop** and **flagged** (`&gt;= 50%` drop — ceased supply in H2).
   - **`H1 = 0` and `H2 &gt; 0`:** **Not flagged** as a drop (no H1 baseline); categorized separately as **`New / H2-only supplier`**.
   - **`H1 = 0` and `H2 = 0`:** **Excluded / not flagged** (`No supply in either period`).

```