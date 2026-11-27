# Step 6E-D7 — Financial Summary API integration

## Delivered
- Extended existing authenticated GET `/pricing-cases/{case_id}/draft/financial-summary` response with `provisional_regions` (resource cost and revenue by Onshore/Offshore) and `provisional_bench_cost` (5% of total regional resource cost).
- Uses the existing D6 `calculate_resource()` with approved effective-rate revenue, conditional unused capacity, and USD-only validation.
- All calculations remain read-only. No SQL schema changes or Project Track writes.
- Maintains `status='blocked'`, `total_cost=None`, `total_revenue=None`, `cm_pct=None` and null projected GM fields until saved Additional Costs, FX/rounding, cost-floor and GM inputs are verified. The new fields are explicitly *provisional*, not approved quote totals.
- If any resource lacks effective rates, USD currency, or unused-capacity coverage, no provisional monetary totals are returned. Existing effort metrics remain available.

## Gaps and precautions
- No verified saved-state/commit contract for `pt.draft_additional_cost`; do not assume zero Additional Costs or count unsaved rows.
- No validated actual/projected GM formula. 35% and 40% remain business targets.
- No approved non-USD FX source or rounding mode; no display rounding applied.
- `session.begin()` does not guarantee snapshot-consistent reads under SQL Server default isolation.
- No authenticated live SQL Server response was executed in this environment.
- Existing creator-only authorization and Project Track elevated Windows account exception remain unchanged.

## Files changed
- `backend/src/price_track/services/financial.py`
- `backend/src/price_track/schemas/financial.py`
- New `backend/tests/unit/test_d7_preview.py`
