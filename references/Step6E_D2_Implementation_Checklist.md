# Step 6E-D2 — Implementation and verification checklist

**Starting baseline:** user-reported Python 3.13 local suite: **43 passed, 15 skipped**. Re-run on the latest backend before coding. No Step 6F work.

## Phase 0 — Protect current implementation

- [ ] Create a reviewed source-control commit and safe backup; exclude `.env`, `.venv`, `.bak` and credentials.
- [ ] Re-run `python -m pytest tests -q` with live opt-in flags disabled; record pass/fail/skip separately.
- [ ] Confirm workbook version and financial decision register; never treat verbal source approval as specific formula approval.

## Phase 1 — Implement only traceable, policy-neutral math

- [ ] Preserve `effort`, `workbook_row_cost`, `workbook_target_revenue`, `contribution_margin` as separately named reference calculations.
- [ ] Add validation tests for zero/full billability, Decimal boundaries, missing/invalid values, both delivery sides and regional summation.
- [ ] Keep financial preview status `blocked` and totals `null` where mandatory policy inputs are missing.
- [ ] Expand workbook parity fixtures with traceable cell addresses and expected cached values; distinguish cached values from recalculation.

## Phase 2 — Decision-gated financial totals (do not implement until corresponding FIN decision recorded)

- [ ] FIN-01: Implement approved revenue mode and explicitly handle editable price vs target CM.
- [ ] FIN-02/03: Implement unused-capacity and bench rules with tests preventing double counting.
- [ ] FIN-04/12: Implement approved rate precedence, currency, FX and rounding; audit override provenance.
- [ ] FIN-05/10/18: Include only committed/saved Additional Costs; clarify IP/product and snapshot boundaries.
- [ ] FIN-06: Implement fixed-overhead warnings only with approved floor inputs.
- [ ] FIN-07/08/15: Calculate regional/overall projected GM from approved vertical factors; compare against separate 35%/40% targets.
- [ ] FIN-11: Define typed error/undefined handling for zero revenue and absent inputs.

## Phase 3 — APIs, integration and acceptance

- [ ] Preserve authenticated read-only financial preview until full financial-summary contract is approved.
- [ ] Verify case/draft authorization and consistent reads under concurrent resource edits; document snapshot limitations.
- [ ] Add unit, API, workbook-parity and read-only SQL integration tests; no live database writes without explicit approval.
- [ ] Verify Step 6B–6D regression behavior and unchanged SQL schemas.
- [ ] Report passed, failed, skipped, blocked separately; record remaining FIN decisions and deployment security exceptions.
- [ ] Obtain user sign-off before Step 6F.

## Local non-writing commands

```powershell
cd D:\Price_Track_Finalackend
$env:RUN_LOCAL_SQL_INTEGRATION='0'
$env:RUN_CASE_TRANSACTION_TESTS='0'
$env:RUN_RESOURCE_TRANSACTION_TESTS='0'
$env:RESOURCE_TEST_WRITES_APPROVED='NO'
$env:RESOURCE_TEST_BACKUP_VERIFIED='NO'
.\.venv\Scripts\python.exe -m pytest tests -q
```

**Acceptance:** Never report full financial engine completed solely because effort preview and reference math pass. Explicit decisions and formula parity for complete totals are required.
