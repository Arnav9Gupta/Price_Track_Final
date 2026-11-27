# Step 6F — V3/V4 SQL Server integration test guide

## Scope
One pytest module: `tests/integration_sql/test_scenario_live_v3_v4.py`.
- **V3**: Create → Save → Compare → Apply, checking Current Draft isolation and persisted Apply changes.
- **V4**: Reject stale Current Draft changes and roll back Apply when an audit write fails.

The tests create a new synthetic Pricing Case, Working Draft and resource **inside an outer SQL transaction**. Service-level commits use savepoints; the outer transaction rolls back in `finally`. The test checks that the case and scenario do not remain afterward. It does not delete existing records or change schemas. **V4 does not test simultaneous SQL Server connections, deadlocks, or cross-connection lock contention.** Those remain pending and should not be reported as passed.

## Review before running
1. Use the migrated `PriceTrack_Dev` database and local development-only SQL Server. Confirm `snapshot_contract_version` exists.
2. Ensure the existing Step 5A synthetic Project Track identity is available. This test only reads Project Track identity data.
3. Review the module's fixture creation, outer rollback, SQLAlchemy `join_transaction_mode='create_savepoint'`, and opt-in gates. SQL Server / ODBC transaction/savepoint behavior can differ; **do not run against production**.
4. Confirm your normal local database protection and recovery arrangements. Do not use this module to bypass application authentication; it invokes service code with a known synthetic principal, not a public API endpoint.
5. The test's synthetic opportunity identifier may be rejected by database constraints not visible in the source. If so, stop and review the actual constraint; do not weaken constraints or reuse business records.

## Copy file
Copy `tests/integration_sql/test_scenario_live_v3_v4.py` into `D:\Price_Track_Final\backend\tests\integration_sql\`.

## Safe discovery (no writes)
```powershell
cd D:\Price_Track_Final\backend
.\.venv\Scripts\python.exe -m pytest tests/integration_sql/test_scenario_live_v3_v4.py --collect-only -q
```

## Explicit opt-in for isolated development SQL writes
**Only after reviewing and authorizing the fixture and confirming the correct database**:
```powershell
$env:RUN_SCENARIO_TRANSACTION_TESTS = '1'
$env:SCENARIO_TEST_WRITES_APPROVED = 'YES'
$env:SCENARIO_TEST_ISOLATION_APPROVED = 'YES'
.\.venv\Scripts\python.exe -m pytest tests/integration_sql/test_scenario_live_v3_v4.py -v -x
```
Expected if all local SQL constraints and savepoint behavior are compatible: **2 passed**. Do not claim this result until actually observed.

## Reset gates
```powershell
Remove-Item Env:RUN_SCENARIO_TRANSACTION_TESTS -ErrorAction SilentlyContinue
Remove-Item Env:SCENARIO_TEST_WRITES_APPROVED -ErrorAction SilentlyContinue
Remove-Item Env:SCENARIO_TEST_ISOLATION_APPROVED -ErrorAction SilentlyContinue
```

## Acceptance and failures
- `2 skipped`: opt-in gates not set; not a pass.
- SQL schema/constraint failure: inspect local schema, do not alter production or disable guards.
- A cleanup assertion failure: stop, inspect the test-created UUIDs and transaction state before retrying.
- If SQL Server rejects savepoint-based rollback or session nesting, stop and redesign the isolated fixture. Do not replace the outer rollback with broad cleanup SQL.
- V3/V4 passing does **not** certify multi-connection concurrency. A separate controlled, approved test environment is needed for that property.

## Regression
Run the unchanged full non-writing suite once after review, with all write opt-ins removed:
```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
```
The previous baseline was 98 passed / 15 skipped. The new live tests should skip without opt-ins, so the skip count may increase by two.
