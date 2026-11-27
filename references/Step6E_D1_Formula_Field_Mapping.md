# Step 6E-D1 — Excel → Python → SQL Server mapping

**Source:** uploaded `Margin Calculator_new 1(6).xlsx` and `backend (4).zip`. Cell addresses are formula locations; cached workbook outputs were not independently recalculated.

| Financial concept | Workbook source | Python implementation | SQL input | Status |
|---|---|---|---|---|
| People | `Revenue & Cost_Onshore!F9`; Offshore `F9` | `EffortInputs.people` | `pt.draft_resource.people` | Mapped |
| Months | Regional `G9` | `EffortInputs.months` | `pt.draft_resource.months` | Mapped |
| Billability | Regional `H9` | `EffortInputs.billability_pct` | `pt.draft_resource.billability_pct` | Mapped |
| Hours/month | Regional `O4=160` | `EffortInputs.hours_per_month` | `pt.working_draft.hours_per_month` | Mapped; 160 is workbook example |
| Committed / billable hours | Regional `L9` factors | `effort()` | Fields above | Implemented preview |
| Unused capacity percentage | Not independent cost formula | `effort()` / `ResourceResponse` | `billability_pct` | Implemented percentage; cost blocked |
| Onshore rate | Onshore `I9` VLOOKUP rate card `B4:H163` | `workbook_row_cost` accepts rate | `original_cost_rate`, `effective_cost_rate`, `role_ref` | Rate resolver/precedence blocked |
| Offshore rate | Offshore `I9` VLOOKUP rate card `B4:K163` | same | same plus `rate_currency`, `rate_source_ref` | FX/precedence blocked |
| Row cost | Regional `L9=F9*G9*$O$4*H9*I9` | `workbook_row_cost()` | resource + draft fields | Reference math implemented; final cost policy blocked |
| Target-derived revenue | Regional `M9=L9/(1-$E$5)` | `workbook_target_revenue()` | target CM has no confirmed per-case mapping | Reference math only |
| Editable-price revenue | Not workbook M9 rule | Not implemented as approved pricing mode | `effective_price_rate` | Conflict FIN-01 |
| CM | `Margin_Summary!E6:E7,E10` | `contribution_margin()` | computed costs/revenues | Pure function only |
| Bench | `Margin_Summary!C8,H8` | No approved financial total | No verified policy field | Blocked FIN-03 |
| IP/product | `IP_Product Cost!G5:G17`; summary `C9:D9` | Not implemented | Not verified | Blocked FIN-10 |
| Four Additional Costs | Not in workbook summary | Not implemented | `pt.draft_additional_cost` exists, but save/inclusion contract unverified | Blocked FIN-05 |
| Projected onshore GM | `Margin_Summary!F6`; vertical `O2:O8` | Not implemented | case vertical mapping not confirmed | Blocked FIN-07/08/15 |
| Projected offshore GM | `Margin_Summary!F7`; vertical `N2:N8` | Not implemented | same | Blocked |
| Overall projected GM | `Margin_Summary!F10`; vertical `M2:M8` | Not implemented | same | Blocked |
| Fixed overhead floor | No verified formula | Not implemented | No approved threshold/allocation | Blocked FIN-06 |
| Currency/rounding | Rate card `J4,K4`; no consistent final rounding policy | Decimal precision 60 in reference math | `rate_currency`, rates | Blocked FIN-04/12 |

**Exact worksheet name:** `Revenue & Cost_Offshore ` includes a trailing space. Avoid substituting GM targets (35% Onshore, 40% Offshore) for calculated GM. Avoid treating missing rates as zero.
