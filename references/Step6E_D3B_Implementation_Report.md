# Step 6E-D3B Implementation Report

## Scope and evidence
Source: `PriceTrack_Step6E_D2_Source_And_Reports(1).zip`; policy gates: `Step6E_D3B_Implementation_Plan.md` and D3A specification. This release implements the **safe reference-math subset** of D3B, not final pricing-policy integration. No source workbook or database was modified.

## Code changes
- `backend/src/price_track/calculations/reference_totals.py`: added `WorkbookReferenceProject` and `reference_project()` to aggregate Onshore and Offshore **reference** cost and target-derived revenue. These totals explicitly exclude bench, IP, Additional Costs, FX, and GM and are **not** `Margin_Summary!C10/D10`.
- Added `reference_price_revenue()` for explicit billable-hours × price-rate comparison, and `compare_reference_revenue()` to show target-CM-derived and editable-price-derived results side by side. No policy precedence is chosen.
- `backend/tests/unit/test_d3b_reference_policy.py`: 12 new cases cover region/project totals, zero billability, undefined CM, invalid/nonfinite inputs, price-method comparison, and unrounded Decimal arithmetic.
- Existing FinancialPreview API, its blocked status, authentication, Step 6B–D code, and SQL connection logic are unchanged.

## Remaining policy gates
FIN-01/04/11/12: pricing mode, rate provenance, FX and rounding; FIN-02/03: unused capacity and bench; FIN-05/10/18: saved Additional Costs and IP; FIN-07/08/15: vertical factors and GM; FIN-06: fixed overhead; FIN-13/14/16: authorization, concurrency and database-enforced read-only access. Obtain explicit, versioned business decisions with numerical examples before implementing these as production calculations.

## Validation
`PYTHONPATH=src ... python -m pytest tests -q` returned **64 passed, 15 skipped**, 0 failed in this environment. No live SQL writes or production integrations were run. Revalidate on Windows Python 3.13 before sign-off.
