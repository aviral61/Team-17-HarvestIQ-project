# HarvestIQ – Decision Log

## 2026-12-27 – Client Design Review Confirmations

**Client:** Shwetha Hegde  
**Project:** HarvestIQ Phase 1

### 1. Pre-Advance Rate Comparison

- All cooperative purchase rate comparisons use `AMOUNT` recorded before advance deduction.
- The calculation is:

  `true_rate_paid = amount / qty_qtl`

- No rate is compared after advance adjustment.

### 2. Blank `ADVANCE_ADJ` Handling

- Blank `ADVANCE_ADJ` cells are recorded as `0.00` (zero).
- Blank values are never treated as unknown.

### 3. Advance-Only Rows

- Rows containing an advance adjustment but zero or missing supply quantity are set aside in `quarantined_rows`.
- The quarantine reason is recorded as `"advance only"`.

### 4. Chali Mapping

- `Chali` in `REMARKS` is standardized to `RASHI` for analytical reporting.
- Original raw source values are preserved for traceability.

### 5. Saraku and Gorabalu Market Coverage

- Market comparisons are performed only when the relevant APMC has at least 10 distinct days of valid prices in the calendar month.
- If fewer than 10 valid price days are available, the comparison is marked as `"no market data"`.
- No interpolation is applied.

### 6. Public APMC Market Data Sources

Daily Shivamogga and Sagar APMC prices and arrivals for December 2025 to November 2026 will be sourced from:

- **Agmarknet:** https://agmarknet.gov.in
- **CEDA Agri Market Data:** https://agmarknet.ceda.ashoka.edu.in
- **Open Government Data:** https://data.gov.in

### 7. 50% or Greater Member Supply-Drop Comparison and Zero-Supply Rules

#### 7.1 Comparison Periods

Since Phase 1 covers a single 12-month window (December 2025 to November 2026) without prior-year data, the supply-drop comparison uses the following periods:

| Period | Date Range |
|---|---|
| H1 | December 2025 – May 2026 |
| H2 | June 2026 – November 2026 |

#### 7.2 Zero-Supply Handling

| H1 Supply | H2 Supply | Classification | Drop Flag |
|---|---|---|---|
| Greater than 0 | 0 | Ceased supply in H2 | Flagged (100% drop) |
| 0 | Greater than 0 | New / H2-only supplier | Not flagged |
| 0 | 0 | No supply in either period | Excluded / Not flagged |

#### 7.3 Supply-Drop Rule

- Members with positive H1 supply and zero H2 supply are treated as having a 100% supply drop.
- Members with zero H1 supply and positive H2 supply are classified as `New / H2-only supplier`.
- Members with zero supply in both periods are excluded from the supply-drop flag.
- The 50% or greater supply-drop flag applies when the calculated decline is at least 50%.

---

**Status:** Client design review confirmations recorded.  
**Last Updated:** 2026-12-27