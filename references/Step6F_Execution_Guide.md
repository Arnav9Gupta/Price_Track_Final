# Run and review the completed migrated-contract backend

Merge the supplied Price_Track_Final/backend changes into your latest project while retaining local .env and .venv. This package uses the 11 columns you already deployed; it contains no migration and must not be used to recreate or alter tables. Six Step 6F reports are updated under references.

From D:\Price_Track_Final\backend, run safe tests with live flags disabled:
```powershell
Remove-Item Env:RUN_RESOURCE_TRANSACTION_TESTS -ErrorAction SilentlyContinue
Remove-Item Env:RESOURCE_TEST_WRITES_APPROVED -ErrorAction SilentlyContinue
Remove-Item Env:RUN_CASE_TRANSACTION_TESTS -ErrorAction SilentlyContinue
Remove-Item Env:RUN_LOCAL_SQL_INTEGRATION -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe -m uvicorn price_track.main:app_factory --factory --host 127.0.0.1 --port 8000
```
Authentication is unchanged. Real business requests remain 401 until the configured dependency supplies a trusted principal; automated tests use isolated overrides only. No Swagger demo user should be introduced.

After separate approval for local synthetic data, the intended API review sequence is: GET Current Draft financial summary; POST scenario with optional overrides; GET scenario and inspect full resource fields and both revisions; POST /save using its latest scenario revision; confirm Current Draft is unchanged; POST /apply using expected_revision; verify updated resources/committed costs and unchanged staging/unrelated records; compare Current Draft with the saved scenario. A second Apply normally returns 409 because Current Draft no longer equals the capture. A stale scenario is never silently rebased; capture/review fresh inputs instead. Duplicate snapshots may need an explicit lifecycle review rather than bypassing fingerprint validation.

Suggested read-only SSMS checks, only in the approved PriceTrack_Dev context:
```sql
SELECT DB_NAME() AS selected_database;
SELECT scenario_id,case_id,draft_id,snapshot_contract_version,captured_draft_revision
FROM pt.pricing_scenario;
SELECT scenario_id,source_draft_resource_id,original_cost_rate,original_price_rate,
       cost_rate,price_rate,rate_source_ref,experience_snapshot,location_type,notes,rate_currency
FROM pt.scenario_resource;
SELECT scenario_id,hours_per_month,bench_loading_pct,discount_pct,currency_code,calculation_revision
FROM pt.scenario_result;
SELECT draft_id,case_id,applied_scenario_id FROM pt.working_draft;
```
Scope any further comparison to exact authorized case/draft IDs. These queries were not executed here. Existing live-writing suites remain separately opt-in; no new live-writing test is auto-enabled. Before live Apply validation, arrange isolated records, a verified backup, exact-ID tracking and approved cleanup. Do not clear existing cases or baseline rates to make tests pass.

409 troubleshooting: stale draft -> reload/review, do not substitute a new hash; legacy -> create a new full snapshot, not manual promotion; protected Base/applied delete -> respect lifecycle; FK conflict/cascading delete -> review dependents, never delete them blindly; unsupported cost precision -> resolve the committed input contract without rounding; incomplete financial assumptions -> provide approved persisted values through the proper draft workflow. 503 exposes no SQL/login details; inspect authorized server diagnostics privately.
