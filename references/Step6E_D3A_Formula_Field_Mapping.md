# Step 6E-D3A — Excel → Python → SQL Mapping

**Traceability only.** Exact sheet names matter, especially `Revenue & Cost_Offshore ` (trailing space). Formula cells inspected in `Margin Calculator_new 1(7).xlsx` without recalculation.

| Calculation | Workbook source | Python implementation | SQL input | Policy state |
|---|---|---|---|---|
| People / months / billability | Regional `F9/G9/H9` | `EffortInputs` | `pt.draft_resource.people/months/billability_pct` | Verified inputs |
| Hours/month | Regional `O4=160` | `EffortInputs.hours_per_month` | `pt.working_draft.hours_per_month` | Verified input; period meaning review |
| Committed / billable hours | Factors in regional `L9` | `effort()` | Above fields | Verified pure calculation |
| Unused capacity % | Not a separate cost formula in workbook | `effort()` and `ResourceResponse` | `billability_pct` | Verified percentage; cost OPEN |
| Cost/hr lookup | Onshore `I9` VLOOKUP B4:H163 col 6; Offshore `I9` VLOOKUP B4:K163 col 10 | Explicit `WorkbookReferenceRow.cost_rate`; no live resolver | `original_cost_rate`, `effective_cost_rate`, `role_ref`, `rate_source_ref`, `rate_currency` | Lookup OPEN |
| Workbook row cost | Both regional `L9=F9*G9*$O$4*H9*I9` | `workbook_row_cost()`, `reference_row()` | Resource quantities + supplied rate | Verified reference only |
| Indicative selling rate | Onshore `K9=I9/(1-E5)` | `workbook_target_revenue()` related | `effective_price_rate` editable | Revenue precedence OPEN |
| Target-derived row revenue | Both regional `M9=L9/(1-E5)`, `E5=0.5` | `workbook_target_revenue()`, `reference_row()` | No approved target-CM source field | Reference only |
| Regional totals | Both regional `L29/M29=SUM(L9:L28)/SUM(M9:M28)` | `reference_regions()` | Draft resource rows | Reference only |
| Regional CM | `Margin_Summary!E6/E7` | `contribution_margin()`, `reference_regions()` | Calculated cost and revenue | Reference only; zero guard implemented |
| Bench | `Margin_Summary!H8=0.05`, `C8=H8*(C6+C7)` | Not in financial preview | No verified allocation field | OPEN |
| IP/product | `IP_Product Cost!G15/G16/G17`, `Margin_Summary!C9:D9` | Not implemented | No approved modern mapping | OPEN |
| Total cost/revenue/CM | `Margin_Summary!C10/D10/E10` | Preview totals `None` | Resource + bench + IP + saved Additional Costs inputs incomplete | BLOCKED |
| Projected Onshore GM | `Margin_Summary!F6`: E6 × vertical O2:O8 | Not implemented | Vertical and ratio source unverified | OPEN |
| Projected Offshore GM | `Margin_Summary!F7`: E7 × vertical N2:N8 | Not implemented | Vertical and ratio source unverified | OPEN |
| Overall projected GM | `Margin_Summary!F10`: E10 × vertical M2:M8 | Not implemented | Vertical and ratio source unverified | OPEN |
| Vertical factor default | `Vertical-Based GM Calculation!R1=0.8`; M2:O8 special TMT/RCM | Not implemented | Vertical identifier missing mapping | REFERENCE ONLY |
| Fixed overhead | No verified workbook floor formula | Not implemented | No approved fixed-overhead allocation field | BLOCKED |
| FX | `Master File - Rate Card!J4=H4/$B$1`, `K4=I4/93` | No conversion policy | `rate_currency`; FX source absent | OPEN |
| Rounding | Excel calculation behavior, no business stage | Decimal local precision 60; no final rounding | No policy field | OPEN |

## Current API boundary
`GET /pricing-cases/{case_id}/draft/financial-summary` calls `FinancialService.preview`, which uses creator-scoped resource access and returns effort lines/regions. `FinancialPreview` remains `status='blocked'` with `total_cost`, `total_revenue`, `cm_pct`, and projected regional GM as `None`. Reference totals are **not** wired to this API. No SQL writes are required for D3A.
