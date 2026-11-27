# Step 6E-D1 — Financial rules verification

**Evidence inspected:** `Margin Calculator_new 1(6).xlsx` (formulas, not recalculated), `backend (4).zip` source, and the three Step 6E reference Markdown files. **Status: partial; not authorization to implement unresolved totals.** Finance/Tech COE approved using the reference files verbally; this is not a recorded choice among conflicting pricing policies.

## Verified reference-workbook mechanics

| Rule | Evidence | Interpretation / limit |
|---|---|---|
| Committed hours | Onshore `F9*G9*O4`; Offshore same | People × months × hours/month; workbook `O4` is 160. |
| Billable hours | Both regional `L9` formulas include `H9` | Committed hours × billability fraction. |
| Workbook row cost | Onshore and Offshore `L9=F9*G9*$O$4*H9*I9` | Billable hours × workbook cost rate; not necessarily final unused-capacity treatment. |
| Workbook target revenue | Both regional `M9=L9/(1-$E$5)`; `E5=0.5` in sample | Revenue backsolved from cost and target CM. Not interchangeable with editable effective selling price. |
| Regional totals | Regional `L29=SUM(L9:L28)` and `M29=SUM(M9:M28)` | Sum resource rows. |
| Regional CM | `Margin_Summary!E6,E7` | (Revenue − cost)/revenue; zero-revenue behavior needs explicit API handling. |
| Bench loading | `Margin_Summary!C8=$H$8*(C6+C7)`; `H8=0.05` | Workbook example 5%; not approved to stack with unused-capacity charge. |
| Overall CM | `Margin_Summary!C10,D10,E10` | Aggregates regional and workbook IP/bench rows; does not cover the four newer Additional Costs categories. |
| Projected regional GM | `Margin_Summary!F6,F7` | CM × vertical-specific normalized ratio from `Vertical-Based GM Calculation!O2:O8` / `N2:N8`. 35%/40% are separate targets. |
| Rate card | `Master File - Rate Card!G4,I4,J4,K4` | Annual CTC/1920, FX conversions; hardcoded 93 in K4 is not an approved live FX source. |

## Confirmed current backend behavior

- `calculations/workbook.py` defines Decimal-based `effort`, `workbook_row_cost`, `workbook_target_revenue`, `contribution_margin`.
- `services/financial.py` exposes read-only effort preview, regional committed/billable hours and explicit blockers; no completed financial quote is returned.
- `schemas/resources.py` permits editable `effective_cost_rate` and `effective_price_rate`, while the workbook revenue uses target-CM backsolve.
- `repositories/resources.py` reads `pt.draft_resource`; `pt.working_draft.hours_per_month` is available.
- Authentication remains mandatory; SQL Server Project Track account is not database-enforced read-only.

## Rules not established for implementation

FIN-01 revenue precedence; FIN-02 unused-capacity cost inclusion and flag meaning; FIN-03 bench overlap; FIN-04 rate sourcing, overrides and FX; FIN-05/10 saved Additional Costs and IP/product inclusion; FIN-06 fixed overhead floor; FIN-07/08 GM multipliers and vertical mapping; FIN-11 missing-data semantics; FIN-12 rounding; FIN-18 save/version boundary. These are **blocked** for final financial totals. No formula should be selected by inference.

## Decision record required

For each blocked item capture approver, date, selected rule, exact source/version, input example, expected output, API behavior, and test acceptance criteria. Documented confirmation is needed before enabling full totals.
