

\# HarvestIQ – Decision Log



\## 2026-12-26 | Client Design Review Confirmations



\*\*Confirmed By:\*\* Shwetha Hegde  

\*\*Project:\*\* HarvestIQ Phase 1 – Data Foundation and Market Analytics  

\*\*Status:\*\* Confirmed Business Rules \& Documented Assumption



\### 1. Pre-Advance Rate Comparison

\- All cooperative purchase rate comparisons must use the original `AMOUNT` before advance deduction.

\- Calculate the comparison rate using:



&#x20; ```python

&#x20; true\_rate\_paid = amount / qty\_qtl

&#x20; ```



\- Rates must never be compared after advance adjustment.



\### 2. Blank `ADVANCE\_ADJ` Handling

\- Blank `ADVANCE\_ADJ` cells must be treated as `0.00`.

\- Blank values must never be considered unknown or missing amounts.



\### 3. Advance-Only Rows

\- Records containing an advance adjustment but zero or missing supply quantity must be excluded from analytical loading.

\- These records must be moved to `quarantined\_rows`.

\- Quarantine reason: `"advance only"`.



\### 4. Chali Variety Standardization

\- The value `Chali` in `REMARKS` must be standardized to `RASHI` for analytical reporting.

\- Original source values must be preserved for traceability and auditing.



\### 5. Saraku \& Gorabalu – APMC Market Coverage

\- Market comparisons must be performed only when the relevant APMC has at least \*\*10 distinct days of valid prices within the calendar month\*\*.

\- If the minimum coverage requirement is not met:

&#x20; - Mark the comparison as `"no market data"`.

&#x20; - Do not interpolate or estimate missing market prices.



\### 6. Member Supply-Drop Comparison Periods



\*\*Status: Documented Assumption – Not a Client-Confirmed Historical Comparison\*\*



\- Phase 1 covers a single 12-month period: December 2025 – November 2026.

\- Since prior-year data is unavailable, the 50%+ member supply-drop flag will use a half-year comparison.



| Period | Duration |

|---|---|

| H1 | December 2025 – May 2026 |

| H2 | June 2026 – November 2026 |



\- Compare H1 and H2 supply quantities for active members.

\- Flag members whose supply quantity decreases by 50% or more.



\### 7. Implementation and Documentation Requirements

\- Implement all confirmed rules consistently across data cleaning, transformation, validation and analytics.

\- Preserve original source values wherever standardization is applied.

\- Maintain quarantined records with clear reasons.

\- Document the H1 vs H2 comparison as an assumption.

\- Ensure dashboard calculations and final reports follow these decisions.



\---



\*\*Decision Summary:\*\* Five business rules were confirmed during the client design review, and one comparison-period assumption was documented for Phase 1 implementation.



