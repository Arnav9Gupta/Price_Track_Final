# Step 6E-D1 — Decisions to close

**Approval status:** Reference files approved for use verbally. No individual selection among conflicting financial rules has been supplied. Do not mark these resolved based solely on workbook availability.

| ID | Priority | Required recorded decision | Evidence and risk |
|---|---|---|---|
| FIN-01 | BLOCKER | Effective selling rate × billable hours **or** cost/(1−target CM), and when each applies | Regional `M9` vs backend `effective_price_rate` |
| FIN-02 | BLOCKER | Exact cost treatment for billable and unused hours; meaning of `unused_capacity_covered=True` | Workbook `L9` charges billable hours; app has unused-capacity flag |
| FIN-03 | BLOCKER | Keep, replace or combine workbook 5% bench with unused-capacity cost | `Margin_Summary!H8,C8` |
| FIN-04 | BLOCKER | Original/effective rate precedence, source, override audit, FX provider/date | Rate-card VLOOKUP; hardcoded 93 |
| FIN-05 | BLOCKER | Saved state and inclusion of four Additional Costs; region allocation | Not in workbook `C10` formula |
| FIN-06 | BLOCKER | Fixed-overhead component, floor calculation and warning vs rejection | No verified floor formula |
| FIN-07/08 | HIGH | Whether vertical-based GM ratios and fallback 0.8 are approved; 35%/40% as targets or gates | `Margin_Summary!F6:F7`; vertical `M2:O8,R1` |
| FIN-09 | HIGH | Repair/confirm simulation GM lookup, currently pointing at blank source rows | `Margin_Summary!F18:F19` |
| FIN-10 | HIGH | Whether IP/product costs/revenue remain separate from Additional Costs | `IP_Product Cost` and summary row 9 |
| FIN-11 | HIGH | Zero revenue, absent rate, missing vertical and invalid FX response behavior | Workbook IFERROR can hide missing data |
| FIN-12 | HIGH | Decimal precision, rounding stage and FX conversion rules | Required for auditable parity |
| FIN-13/14 | DEPLOYMENT | Role access and concurrent-edit conflict policy | Creator-only access, no version token |
| FIN-15 | HIGH | Business Unit, Capability and vertical source mapping | Current resource schema lacks some fields |
| FIN-16 | DEPLOYMENT | Database-enforced Project Track read-only identity | Windows principal remains elevated |
| FIN-17 | MEDIUM | PM warning role taxonomy and threshold applicability | `Margin_Summary!B14:D14` |
| FIN-18 | HIGH | When calculations become committed and whether snapshots are versioned | Draft save vs scenario apply vs approval |

## How to capture approval

For each ID record **chosen option, formula, approver, approval date, effective workbook version, sample inputs/output, scope, and impact on API/tests**. Decisions can be recorded in this document; no new workbook is required. Until recorded, restrict Step 6E-D2 to pure, source-traceable calculations and blocked-result handling.
