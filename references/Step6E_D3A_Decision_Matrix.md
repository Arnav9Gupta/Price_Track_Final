# Step 6E-D3A — Decision Matrix

**Status convention:** VERIFIED = formula or behavior observed; REFERENCE ONLY = workbook mathematics not approved as application policy; OPEN = requires recorded decision; SECURITY GATE = separate deployment blocker. Verbal permission to use the workbook is **not** individual policy approval.

| ID | Topic | Evidence | Status | Decision needed / proposed owner |
|---|---|---|---|---|
| FIN-01 | Revenue mode | Regional `M9= L9/(1-E5)` vs editable `effective_price_rate` | OPEN | Choose mode and precedence; Finance/Pricing |
| FIN-02 | Unused-capacity cost | `unused_capacity_covered`, effort percentage | OPEN | Define flag truth table and cost basis; Tech COE/Finance |
| FIN-03 | Bench loading | `Margin_Summary!H8=0.05`, `C8` | REFERENCE ONLY | Retain/replace/stack with unused capacity; Finance |
| FIN-04 | Rate source and precedence | Rate-card VLOOKUP; original/effective rates | OPEN | Source, override, provenance, currency; Finance/Data |
| FIN-05 | Saved Additional Costs | Four Price Track categories, not workbook summary | OPEN | Save boundary, allocation, row ownership; Finance/Product |
| FIN-06 | Fixed-overhead floor | Business warning requirement; no verified formula | OPEN | Cost floor per role/region and warn vs block; Finance |
| FIN-07 | Regional projected GM | `Margin_Summary!F6/F7` and ratios | REFERENCE ONLY | Confirm vertical factors; 35%/40% target meaning; Finance |
| FIN-08 | Normalized factor | `Vertical-Based GM Calculation!R1=0.8` | REFERENCE ONLY | Validity and maintenance of factors; Finance |
| FIN-09 | Simulation GM | `Margin_Summary!F18/F19` lookup rows 15–21 | OPEN | Repair/approve lookup before simulation; workbook owner |
| FIN-10 | IP/product treatment | `IP_Product Cost`, `Margin_Summary!C9:D9` | OPEN | Separate or replace with Additional Costs; Finance |
| FIN-11 | Missing/zero input behavior | `IFERROR` in workbook, typed backend errors | OPEN | Zero revenue, missing rate/FX/vertical handling; Finance/Engineering |
| FIN-12 | Rounding/FX | Decimal functions; rate card `K4=I4/93` | OPEN | Precision, rounding stage, FX source/date; Finance |
| FIN-13 | Roles | Current creator-only resource access | OPEN | Tech COE and finance view/edit scope; Product/Security |
| FIN-14 | Concurrency | No version token; lock-based writes | OPEN | Last-write-wins vs version conflicts; Engineering/Product |
| FIN-15 | Vertical and BU/capability | Workbook `Margin_Summary!C4`; resource schema gaps | OPEN | Authoritative mapping; Data/Product |
| FIN-16 | Project Track DB permissions | Windows sandbox identity elevated | SECURITY GATE | Separate read-only SQL principal for real data; DBA |
| FIN-17 | PM advisory | `Margin_Summary!B14:D14` | OPEN | PM role taxonomy and warning scope; Delivery |
| FIN-18 | Financial commit boundary | Draft vs scenario vs approval | OPEN | Saved/unsaved state and snapshots; Product/Finance |

## Minimum sign-off record
For each OPEN item capture: **chosen policy, approver, approval date, version/effective date, exact formula or reference, SQL input ownership, one numeric worked example, expected API response, and tests**. Do not change an OPEN item to APPROVED solely because source files were approved for use.

## D3B safe scope
Pure workbook reference formulas and additional tests may proceed; activation of complete quote totals, projected GM and fixed-overhead alerts remains gated.
