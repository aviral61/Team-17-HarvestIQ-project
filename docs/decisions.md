# HarvestIQ – Decision Log

## 2026-12-27 – Client Design Review Confirmations

**Client:** Shwetha Hegde

### 1. Pre-Advance Rate Comparison

- All cooperative purchase rate comparisons use `AMOUNT` recorded before advance deduction.
- Calculation: `true_rate_paid = amount / qty_qtl`
- No rate is compared after advance adjustment.

### 2. Blank `ADVANCE_ADJ` Handling

- Blank `ADVANCE_ADJ` cells are recorded as `0.00` (zero).
- Blank values are never treated as unknown.

### 3. Advance-Only Rows

- Rows containing an advance adjustment but zero or missing supply quantity are set aside in `quarantined_rows`.
- Quarantine reason: `"advance only"`.

### 4. Chali Mapping

- `Chali` in `REMARKS` is standardized to `RASHI` for analytical reporting.
- Original raw source values are preserved.

### 5. Saraku and Gorabalu Market Coverage

- Market comparisons are performed only when the relevant APMC has at least 10 distinct days of valid prices in the calendar month.
- If fewer than 10 valid price days are available, the comparison is marked `"no market data"`.
- No interpolation is applied.

### 6. Public APMC Market Data Sources

Daily Shivamogga and Sagar APMC prices and arrivals (December 2025 – November 2026) are sourced from:

- **Agmarknet:** https://agmarknet.gov.in
- **CEDA Agri Market Data:** https://agmarknet.ceda.ashoka.edu.in
- **Open Government Data:** https://data.gov.in

### 7. 50% or Greater Member Supply-Drop Comparison and Zero-Supply Rules

#### 7.1 Comparison Periods

Since Phase 1 covers a single 12-month window (December 2025 – November 2026) without prior-year data, the supply-drop flag compares:

- **H1:** December 2025 – May 2026
- **H2:** June 2026 – November 2026

#### 7.2 Zero-Supply Rules

| H1 Supply | H2 Supply | Classification | Drop Flag |
|---|---|---|---|
| H1 > 0 | H2 = 0 | 100% supply drop – Ceased supply in H2 | Flagged |
| H1 = 0 | H2 > 0 | New / H2-only supplier | Not flagged |
| H1 = 0 | H2 = 0 | No supply in either period | Excluded / Not flagged |

#### 7.3 Supply-Drop Criteria

- Members with positive H1 supply and zero H2 supply are treated as having a 100% supply drop.
- Members with zero H1 supply and positive H2 supply are categorized as `New / H2-only supplier`.
- Members with zero supply in both periods are excluded from the supply-drop flag.
- A member is flagged when the calculated supply decline is greater than or equal to 50%.

---

**Status:** Client design review confirmations recorded.

**Last Updated:** 2026-12-27