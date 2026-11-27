# Price Track — Step 6E-D4 Financial Policy Decision Record

**Status:** Draft for Finance / Tech COE sign-off · **Date:** 2026-11-25  
**Code baseline:** Step 6E-D3B, user-reported Windows Python 3.13 regression **64 passed / 15 skipped**.  
**Approval boundary:** Finance/Tech COE verbally approved *use of the reference files*, not the individual pricing choices below. No unrecorded choice is marked approved.

## Decisions required to activate a complete financial quote

| ID | Decision to record | Source evidence / worked example | Current status | Owner to confirm |
|---|---|---|---|---|
| FIN-01 | Choose authoritative quote revenue: editable `effective_price_rate × billable_hours`, workbook target-CM backsolve, or explicitly selectable modes. Define override precedence. | `Revenue & Cost_Onshore!L9=F9*G9*$O$4*H9*I9`; `M9=L9/(1-$E$5)` with `E5=0.5`. For 1,536 billable hours and $55 cost/hr, workbook cost $84,480 and target-CM revenue $168,960; at editable $105/hr, price-based revenue $161,280. **Illustrative comparison, not approved quote.** | OPEN | Finance / Pricing |
| FIN-02 | Define exact `unused_capacity_covered=True/False` cost truth table, whether cost basis is billable or committed hours, and how billability interacts with that flag. | 2 people × 6 months × 160 hours = 1,920 committed; at 80% billability = 1,536 billable and 384 unused hours. Cost basis differs by 384 × rate. | OPEN | Tech COE / Finance |
| FIN-03 | Decide whether workbook 5% bench loading is retained, replaced by, or combined with unused-capacity cost. Specify double-counting guard. | `Margin_Summary!H8=0.05`; `C8=H8*(C6+C7)`. | OPEN | Finance |
| FIN-04 | Confirm authoritative baseline rate source, original/effective precedence, permitted manual edits, currency and audit of deviations. | Workbook rate-card VLOOKUP and `pt.draft_resource.original_*_rate`, `effective_*_rate`, `rate_source_ref`, `rate_currency`. | OPEN | Finance / Data |
| FIN-05 | Define the four Additional Costs, when a row becomes **saved**, regional/overall allocation, and treatment of draft unsaved edits. | Leadership Oversight; Cost Allocations; Organization-Wide; Billing/Invoicing. Not mapped to `Margin_Summary!C10` directly. | OPEN | Finance / Product |
| FIN-06 | Provide fixed overhead floor by region/role and allocation; confirm warning versus submission block. | Business requirement exists; workbook does not establish a floor formula. | OPEN | Finance leadership |
| FIN-07 | Confirm whether projected Onshore/Offshore GM uses workbook vertical ratios; whether 35%/40% are targets only or workflow gates. | `Margin_Summary!F6=E6 × vertical O-column ratio`; `F7=E7 × N-column ratio`. Targets are not calculated results. | OPEN | Finance / Pricing |
| FIN-08 | Approve vertical factor source, effective date, refresh, and workbook `R1=0.8` fallback. | `Vertical-Based GM Calculation!M2:O8`; TMT/RCM branch. | OPEN | Finance |
| FIN-10 | Decide whether IP/Product is separate, superseded by Additional Costs, or excluded. | `IP_Product Cost` and `Margin_Summary!C9:D9`. | OPEN | Finance |
| FIN-11 | Define API semantics for missing rates, zero revenue, missing vertical, missing FX, and target CM of 100%. | Workbook `IFERROR` uses zero/text placeholders; backend should use typed unavailable/error states. | OPEN | Finance / Engineering |
| FIN-12 | Approve rate/currency precision, rounding method and stage, FX source, quote currency and FX date. | Workbook offshore rate card includes hardcoded `93` conversion; **not** approved current FX. | OPEN | Finance |
| FIN-15 | Confirm authoritative case vertical, business unit and capability mapping. | Workbook `Margin_Summary!C4`; current resource schema does not establish all mappings. | OPEN | Data / Product |
| FIN-18 | Define when financial inputs become committed: Save Draft, Apply Scenario or Submit; version/snapshot boundary. | Draft workflow and saved-only Additional Costs requirement. | OPEN | Product / Finance |

## Separate implementation / deployment decisions

| ID | Topic | Status / gate |
|---|---|---|
| FIN-09 | Simulation GM references `Margin_Summary!F18:F19` point to blank `Vertical-Based GM Calculation!A15:C21` in inspected mapping. **BLOCK simulation GM until repaired/approved.** |
| FIN-13 | Tech COE / Sales / Finance access beyond current creator-only policy. **OPEN; authorization gate.** |
| FIN-14 | Last-write-wins vs version-based concurrency detection. **OPEN; consistency gate.** |
| FIN-16 | Windows account has elevated Project Track sandbox rights. **SECURITY GATE** before real data / deployment; application SELECT-only methods are not DB-enforced read-only. |
| FIN-17 | PM advisory threshold/role taxonomy. **OPEN; optional warning.** |

## Approval record to fill in for each decision

- **Decision ID:**
- **Chosen policy (exactly one rule):**
- **Approver and role:**
- **Approval date and effective version:**
- **Source workbook cell / business document:**
- **Authoritative SQL input field and owner:**
- **Worked numeric example (inputs → expected outputs):**
- **Currency, precision and rounding:**
- **Expected API result / warning / blocker:**
- **Required unit, API and integration tests:**
- **Status:** OPEN / APPROVED / REJECTED / DEFERRED

**Approval rule:** Do not convert OPEN to APPROVED solely because the workbook is approved for reference. Obtain the actual chosen policy and a numerical expected result.
