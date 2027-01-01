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

## 2026-12-31 – AGM One-Page Member Statement Change Request *(Accepted by Client)*

**Client:** Shwetha Hegde

- **Request:** Board requested a one-page statement per member for the AGM showing quantity supplied, cooperative average rate paid, and Shivamogga APMC average.
- **Privacy & Matching Boundary:** All outputs are keyed strictly by `MEMBER_NO` with `PARTY_NAME` and `MOBILE` excluded per BRD R11 and Annexure A.4. Name matching and printing are handled locally inside the cooperative office using its internal member register.
- **Release 1.0 Interim Deliverable (`2027-01-21`):** Confirmed in writing that a member-level summary CSV keyed by `MEMBER_NO` (total supplied `qty_qtl`, cooperative average `true_rate_paid`, and Shivamogga APMC average) will be delivered by **2027-01-21** alongside the core Release 1.0 deliverables.
- **Release 2.0 Commitment & Scope Trade-Off:**
  - **Assumed AGM Date *(Team Assumption)*:** Assumed to be **no earlier than 2027-02-07**.
  - **Committed Delivery Date:** Automated one-page per-member PDF AGM statements delivered by **2027-01-31** (generated from the reconciled 12-month clean tables).
  - **Scope Trade-Off:** Arrival forecasting and secondary forecasting model extensions move from Release 2.0 to **Month 3 (`2027-02-21` onward)**, retaining core price forecasting in Release 2.0.
- **Full 12-Month Build Condition:** Written client approval to load January–November 2026 must be received on or before **2027-01-05**. Any delay in full-year approval past `2027-01-05` shifts the `2027-01-31` delivery date day-for-day.

---

**Status:** Approved for December 2025 data slice only; 30 Dec `NM`/blank `MEMBER_NO` rules recorded; 31 Dec AGM one-page statement Release 2.0 plan accepted by client.

**Last Updated:** 2026-12-31
