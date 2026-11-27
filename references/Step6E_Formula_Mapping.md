# Step 6E-A — Excel-to-Backend Financial Formula Mapping

**Evidence:** `Margin Calculator_new 1(5).xlsx` (formula cells read without modifying workbook); `backend (2).zip` Python source. This is a **traceability mapping**, not an approved implementation specification. Excel formula results were not recalculated in this review.

## Resource row formulas

| Calculation | Workbook cell / formula | Backend source candidate | Status / issue |
|---|---|---|---|
| Onshore quantity | `Revenue & Cost_Onshore!F9` (people), `G9` (months), `H9` (billability) | `pt.draft_resource.people`, `months`, `billability_pct`, `delivery_side='Onshore'` | Input mapping available |
| Onshore hours/month | `Revenue & Cost_Onshore!O4 = 160` | `pt.working_draft.hours_per_month` | Input mapping available; confirm period definition |
| Onshore cost/hr | `Revenue & Cost_Onshore!I9 = IFERROR(VLOOKUP(D9,'Master File - Rate Card'!$B$4:$H$163,6,0),0)` | `original_cost_rate` / `effective_cost_rate`; `role_ref` | Lookup contract unresolved; avoid treating missing role as zero |
| Onshore annual CTC | `Revenue & Cost_Onshore!J9 = IFERROR(VLOOKUP(D9,'Master File - Rate Card'!$B$4:$H$163,5,0),0)` | No confirmed draft resource annual CTC field | Not required for basic cost, source gap |
| Onshore indicative selling rate | `Revenue & Cost_Onshore!K9 = IFERROR(I9/(1-$E$5),0)`; `E5=0.5` | `effective_price_rate` exists, but is editable | **Conflict:** backsolved target CM vs entered selling rate |
| Onshore row cost | `Revenue & Cost_Onshore!L9 = F9*G9*$O$4*H9*I9` | people, months, hours/month, billability, cost/hr | Formula confirmed in workbook; unused-capacity policy unresolved |
| Onshore row revenue | `Revenue & Cost_Onshore!M9 = L9/(1-$E$5)` | Candidate: effective selling rate and billable hours | **Conflict:** workbook ignores effective selling price for revenue |
| Offshore cost/hr | `Revenue & Cost_Offshore !I9 = IFERROR(VLOOKUP(D9,'Master File - Rate Card'!$B$4:$K$163,10,0),0)` | same resource fields with `delivery_side='Offshore'` | Lookup source/FX unresolved |
| Offshore row cost | `Revenue & Cost_Offshore !L9 = F9*G9*$O$4*H9*I9` | same quantities and effective cost | Workbook rule confirmed |
| Offshore row revenue | `Revenue & Cost_Offshore !M9 = L9/(1-$E$5)` | effective price candidate | Conflict as above |
| Regional totals | Both regional sheets `L29=SUM(L9:L28)`, `M29=SUM(M9:M28)` | Aggregate by `delivery_side` and draft | Ready after row rules approved |

**Note:** The offshore sheet's exact name contains a trailing space: `Revenue & Cost_Offshore `; references above preserve that distinction.

## Summary, margin and overhead formulas

| Metric | Exact workbook location | Workbook logic | Implementation caveat |
|---|---|---|---|
| Onshore total cost/revenue | `Margin_Summary!C6/D6` | Links `Revenue & Cost_Onshore!L29/M29` | Requires agreed row formulas |
| Offshore total cost/revenue | `Margin_Summary!C7/D7` | Links `Revenue & Cost_Offshore !L29/M29` | Requires agreed row formulas |
| Regional CM | `Margin_Summary!E6/E7` | `(D6-C6)/D6`, `(D7-C7)/D7` | No zero-revenue guard in regional formulas; define error behavior |
| Bench loading | `Margin_Summary!H8=0.05`, `C8=$H$8*(C6+C7)` | 5% of summed regional cost | Label says adjustable 5–10%; confirm default/range and overlap with unused capacity |
| IP/product cost | `IP_Product Cost!G5:G13=IFERROR(Erow*Frow,"-")`; `G15=SUM(G5:G13)` | Sum of product/unit cost × quantity | Workbook explicitly calls this placeholder |
| IP/product revenue | `IP_Product Cost!G16` | Manual deal revenue input | Not a rate-based resource formula |
| IP margin | `IP_Product Cost!G17=IFERROR((G16-G15)/G16,"-")` | IP-only margin | Clarify whether IP/product is in scope |
| Total cost | `Margin_Summary!C10=SUM(C6:C9)` | Onshore + Offshore + bench + IP/product | Four Additional Costs are **not** represented by this formula |
| Total revenue | `Margin_Summary!D10=SUM(D6:D9)` | Regional + IP/product revenue | `D8` blank in workbook |
| Total CM | `Margin_Summary!E10=IFERROR((D10-C10)/D10,"-")` | Margin on total revenue | Return typed undefined/error, not string `-`, in API |
| Onshore projected GM | `Margin_Summary!F6=IFERROR(IF(C4="","",E6*INDEX('Vertical-Based GM Calculation'!$O$2:$O$8,MATCH(C4,'Vertical-Based GM Calculation'!$A$2:$A$8,0))),"N/A")` | Onshore CM × vertical normalized onshore GM ratio | Ratio source and target GM are distinct |
| Offshore projected GM | `Margin_Summary!F7` analogous, uses `$N$2:$N$8` | Offshore CM × normalized offshore GM ratio | Distinguish 40% target from projected GM |
| Overall projected GM | `Margin_Summary!F10` analogous, uses `$M$2:$M$8` | Total CM × normalized overall GM ratio | Validate ratio ownership and freshness |
| Vertical normalized ratios | `Vertical-Based GM Calculation!M2:O8` | For TMT/RCM, use observed GM/CM ratio; otherwise `R1=0.8` | Source workbook policy, not necessarily current approved policy |
| Simulation projected revenue | `Margin_Summary!D18=D18 formula IFERROR(C18/(1-E18),"-")`; `D19` analogous | Cost / (1-target CM) | Requires 0≤target CM<1 and cost definition |
| Simulation projected GM | `Margin_Summary!F18/F19` | Looks up `Vertical-Based GM Calculation!C15:C21` matched on `A15:A21` | **Potential broken reference:** inspected rows 15–21 are blank |
| PM check | `Margin_Summary!B14:D14` | Counts FTEs and detects Manager/Scrum role labels; warning when >4 FTE and no PM | Advisory only; role-name mapping needed |
| Governance | `Governance!C13=250000`, `C14=1000000`, `C15=0.5` | Revenue and GM approval thresholds | Approval workflow out of Step 6E scope unless separately approved |

## Rate-card formulas and traceability

- `Master File - Rate Card!B4 = CONCATENATE(C4," | ",D4)` builds role/experience key; region worksheets look up this key from their role column `D9:D28`.
- `Master File - Rate Card!G4 = F4/1920` onshore cost/hr from annual CTC.
- `Master File - Rate Card!I4 = H4/1920` offshore INR cost/hr.
- `Master File - Rate Card!J4 = H4/$B$1` offshore annual CTC converted to USD; `$B$1` must be validated as an exchange-rate source.
- `Master File - Rate Card!K4 = I4/93` converts INR hourly cost with a hardcoded factor; do not assume `93` is a current approved FX rate.
- Backend `pt.draft_resource` contains `role_ref`, `original_cost_rate`, `original_price_rate`, `effective_cost_rate`, `effective_price_rate`, `rate_source_ref`, `rate_currency`. **No verified backend rate resolver is implemented in the inspected ZIP.**

## Business requirements not established by workbook formulas

| Requirement | Available evidence | Gap |
|---|---|---|
| Unused Capacity % | `ResourceResponse.unused_capacity_pct=(1-billability_pct)*100` | Confirm whether `unused_capacity_covered=True` means include/exclude unused cost; wording ambiguous |
| Additional Costs | Updated Price Track workflow: Leadership Oversight, Cost Allocations, Organization-Wide Costs, Billing and Invoicing; save-to-count | No approved workbook formula or inspected Step 6D repository for these four items |
| Fixed overhead floor | Requirement to warn when price is below unavoidable overhead component | No approved per-hour fixed-cost value/allocation formula |
| Regional targets | Onshore 35%, Offshore 40% business targets | Targets are not the workbook's `E5=50%` CM assumptions nor its projected GM outputs |
| Manual price overrides | Step 6D `effective_price_rate` is editable | Workbook's `M9=L9/(1-E5)` must not silently override explicit selling prices |
| Currency and rounding | Workbook rate-card conversions, Decimal schema with six rate decimals | Approved conversion source, aggregation precision and rounding rules absent |

## Suggested test vectors (not approved expected financial outputs)

1. One Onshore resource: 2 people, 6 months, 160 hours/month, 80% billability, $50/hr cost, $100/hr price. Compute separately under workbook and price-driven approaches; expected outputs intentionally withheld until policy selected.
2. One Offshore resource, same quantity structure with different rates.
3. Mixed regions; compare sum-of-lines vs round-at-total.
4. Billability 0%, 100%, unused-capacity flag True/False.
5. Revenue 0, target CM 100%, missing role/rate, negative input rejected.
6. Non-USD rates and stale FX reference.
7. Vertical TMT, RCM and non-TMT/RCM to exercise normalization branch.
8. Unsaved vs saved Additional Costs and fixed-overhead price breach.

**Implementation rule:** Use Decimal, pure functions and documented rounding; do not implement unresolved formulas as if approved.
