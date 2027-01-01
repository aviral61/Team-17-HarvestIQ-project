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

### 6. Public APMC Market Data Sources *(Team Assumption)*

Daily Shivamogga and Sagar APMC prices and arrivals (December 2025 – November 2026) are sourced from the following three public portals (recorded as a **team assumption**):

- **Agmarknet:** https://agmarknet.gov.in
- **CEDA Agri Market Data:** https://agmarknet.ceda.ashoka.edu.in
- **Open Government Data:** https://data.gov.in

### 7. 50% or Greater Member Supply-Drop Comparison and Zero-Supply Rules

#### 7.1 Comparison Periods *(Team Assumption)*

Since Phase 1 covers a single 12-month window (December 2025 – November 2026) without prior-year data, the team assumed half-year comparison periods for the supply-drop flag (recorded as a **team assumption**):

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

## 2026-12-28 – December Slice Approval & Recorded Team Assumptions

**Client:** Shwetha Hegde

- **Approval Scope:** Approved for the **December 2025 data slice only**. No work beyond December (January–November 2026) will proceed without prior notification to and approval from the client.
- **Recorded Team Assumptions (per client instruction):**
  1. **50% Supply-Drop Flag Periods (H1 & H2):** Comparing **H1 (`Dec 2025 – May 2026`)** against **H2 (`Jun 2026 – Nov 2026`)** is recorded explicitly as a **team assumption** (since prior-year data is outside Phase 1 scope).
  2. **Three Public APMC Market Data Sources:** Using **Agmarknet** (`https://agmarknet.gov.in`), **CEDA Agri Market Data** (`https://agmarknet.ceda.ashoka.edu.in`), and **Open Government Data Platform India** (`https://data.gov.in`) for Shivamogga and Sagar APMC prices and arrivals is recorded explicitly as a **team assumption**.

---

## 2026-12-30 – Non-Member (`NM`) & Blank `MEMBER_NO` Exclusion

**Client:** Shwetha Hegde (confirming Ganapathi Adiga's 30 Dec instruction)

- **Non-Member (`NM`) Rows (Confirmed):**
  - `NM` rows remain in the clean tables for full row-count reconciliation (BRD R2) and are shown separately per Business Rule 5.
  - `NM` rows are **excluded** from member average rate paid, APMC comparison, and tender margin calculations.

- **Blank `MEMBER_NO` Rows *(Provisional Assumption — Pending Client Decision)*:**
  - Blank `MEMBER_NO` rows are **excluded** from member averages, APMC comparison, and tender margin calculations, and are grouped with the separate non-member group (not treated as members) until the client confirms otherwise.

---

## 2026-12-31 – AGM One-Page Member Statement Change Request *(Pending Client Decision)*

**Client:** Shwetha Hegde

- **Request:** Board requested a one-page statement per member for the AGM showing quantity supplied, cooperative rate paid, and Shivamogga APMC average.
- **Current Status:** Impact, effort, risk, and trade-offs (Option A: full 1-page PDF batch generator displacing `R15`/`R18` vs. Option B: member-level table/CSV by `MEMBER_NO` in Release 1.0 and formatted PDFs in Release 2.0) submitted for client decision. No new code is started until Shwetha confirms.

---

**Status:** Approved for December 2025 data slice only; team assumptions and 30 Dec `NM`/blank `MEMBER_NO` rules recorded; AGM statement change request pending client decision.

**Last Updated:** 2026-12-31
