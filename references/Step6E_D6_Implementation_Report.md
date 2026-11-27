# Step 6E-D6 — Confirmed core financial calculations

## Implemented
Added `backend/src/price_track/calculations/approved_core.py`, an isolated, pure Decimal calculation module. FIN-01: billable hours × effective selling price drives revenue. FIN-02: `unused_capacity_covered=True` charges billable hours only; False charges committed hours. FIN-03: 5% bench on total regional resource cost. FIN-04: effective cost and selling rates only, no baseline fallback. FIN-05: explicit saved Additional Costs input affects overall cost/CM, never regional cost. FIN-07: 35% Onshore and 40% Offshore are targets only, never calculated GM. FIN-12: USD-only inputs, full precision; display rounding requires explicit selection between HALF_UP and HALF_EVEN.

## Not activated
The production Financial Summary endpoint is unchanged and remains blocked. No verified persistence contract exists that can distinguish saved Additional Costs from unsaved edits; `calculate_project` accepts a caller-provided `saved_additional_cost` and cannot authenticate its provenance. Fixed-overhead floor inputs, non-USD FX source, exact rounding mode, projected GM methodology and consistent snapshot policy remain unresolved. No SQL writes or schema changes.

## Integration gates
Before enabling the API: implement a verified saved-cost repository, validate currency provenance and FX, settle display rounding, establish fixed-overhead source and GM methodology, and add authorized SQL Server integration tests. The new pure functions must not be treated as a certified quote endpoint.
