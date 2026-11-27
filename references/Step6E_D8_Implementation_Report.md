# Step 6E-D8 — Saved Additional Costs Integration

## Scope and source
Built on `PriceTrack_Step6E_D7_Partial_API_Integration.zip` (latest supplied D7 package). Existing FastAPI route, authorization, SQL schemas, resource APIs and quote-blocking behavior are unchanged.

## Changes
- `src/price_track/repositories/additional_costs.py`: read-only, parameterized SQL query scoped to the authorized Working Draft ID, joining `pt.draft_additional_cost` to `pt.additional_cost_type`. Restricts to PT5B_1, PT5B_2, PT5B_3 and PT5B_4. Reads committed amount and save metadata, never staged amounts.
- `src/price_track/calculations/saved_additional_costs.py`: Decimal aggregation. Includes only rows with all of `committed_total_cost`, `saved_by`, `saved_at`. Excludes completely unsaved rows, rejects partially populated save metadata, negative/non-finite amounts.
- `src/price_track/services/financial.py`: loads committed rows in the same read-only transaction as the draft and resources, after creator access check; exposes provisional saved amount, item count, overall cost, overall revenue and CM only when all financial resource inputs and saved costs are valid.
- `src/price_track/schemas/financial.py`: optional provisional financial response fields. `status='blocked'`, `total_cost`, `total_revenue`, `cm_pct` and projected GM remain unchanged/unavailable.
- `tests/unit/test_d8_saved_costs.py`: eight non-writing tests.

## Verified synthetic SSMS reference data (user-run)
- D821BBEB-E0F6-5D40-8469-8AB4F6B730DB: 4 saved approved items, 1000.0000
- D8140E92-5BE5-58DB-996F-A8D1658BC506: 4 saved approved items, 1000.0000
- 02A19C49-2C40-5631-BFC0-E131C61754AB: 4 saved approved items, 1000.0000
These are *read-only local verification targets*, not constants in application code.

## Important limitations
- The backend has no verified atomic Save endpoint. A complete set of commit fields is used as evidence of save, but simultaneous transactional updates of `committed_*`, `saved_by` and `saved_at` have not been demonstrated. **Do not infer atomic Save from this implementation.**
- An empty successful query is treated as zero saved Additional Costs; query failures are not treated as zero. The API error handler maps SQLAlchemy database errors to HTTP 503.
- SQL Server `session.begin()` does not guarantee snapshot-consistent reads without an appropriate database isolation policy.
- The committed total is taken as the authoritative saved value; staged values are ignored. No independent recalculation of `committed_total_cost` is performed.
- No live SQL Server access was available. No read-only live API response was executed here. Current GM targets are not achieved GM; full quote remains blocked for FX, rounding, overhead and GM-policy gaps.
