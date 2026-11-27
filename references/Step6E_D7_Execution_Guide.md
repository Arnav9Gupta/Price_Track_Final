# Step 6E-D7 — Local execution guide

1. Back up the working backend and compare/merge the changed source and new test file. Preserve `.env`, `.venv`, database credentials and local configuration.
2. In PowerShell, from `D:\Price_Track_Final\backend`, set:

```powershell
$env:RUN_LOCAL_SQL_INTEGRATION = '0'
$env:RUN_CASE_TRANSACTION_TESTS = '0'
$env:RUN_RESOURCE_TRANSACTION_TESTS = '0'
$env:RESOURCE_TEST_WRITES_APPROVED = 'NO'
$env:RESOURCE_TEST_BACKUP_VERIFIED = 'NO'
.\.venv\Scripts\python.exe -m pytest tests -q
```

Expected with matching source: **82 passed, 15 skipped**.

3. Start FastAPI with ` .\.venv\Scripts\python.exe -m uvicorn price_track.main:app_factory --factory --host 127.0.0.1 --port 8000` and open `http://127.0.0.1:8000/docs`. The financial-summary GET route remains authenticated and returns 401 without configured user authentication. Do not add a demo bypass.
4. New response fields are `provisional_regions` and `provisional_bench_cost`. They may be null for missing inputs. `status` remains `blocked`; never treat these as a complete quote.
5. Verify database health via GET `/health/db` and run approved read-only integration checks separately. Do not enable write tests for this phase.
