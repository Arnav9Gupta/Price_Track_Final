# Step 6E-D8 — Local verification guide

1. Back up your local backend, then review/merge the package `backend/src` and `backend/tests`; preserve `.env`, `.venv` and database backups.
2. From PowerShell in `D:\Price_Track_Final\backend`:

```powershell
$env:RUN_LOCAL_SQL_INTEGRATION = '0'
$env:RUN_CASE_TRANSACTION_TESTS = '0'
$env:RUN_RESOURCE_TRANSACTION_TESTS = '0'
$env:RESOURCE_TEST_WRITES_APPROVED = 'NO'
$env:RESOURCE_TEST_BACKUP_VERIFIED = 'NO'
.\.venv\Scripts\python.exe -m pytest tests -q
```

Expected if identical source: **90 passed, 15 skipped**.

3. Read-only SSMS baseline:

```sql
USE [PriceTrack_Dev];
SELECT c.draft_id, COUNT(*) AS SavedItems, SUM(c.committed_total_cost) AS SavedTotal
FROM pt.draft_additional_cost AS c
JOIN pt.additional_cost_type AS t ON t.cost_type_id=c.cost_type_id
WHERE t.cost_code IN ('PT5B_1','PT5B_2','PT5B_3','PT5B_4')
  AND c.committed_total_cost IS NOT NULL
  AND c.saved_by IS NOT NULL AND c.saved_at IS NOT NULL
GROUP BY c.draft_id ORDER BY c.draft_id;
```

Compare the three previously observed draft IDs and their 1000.0000 totals. Do not hardcode or write these values.

4. Check Swagger route `GET /pricing-cases/{case_id}/draft/financial-summary`. Without real auth, 401 is expected; this verifies protection, not calculation. Authorized live preview requires the application's legitimate authentication configuration or isolated test-only overrides. Do not disable auth or run live writes.

5. The endpoint returns `provisional_total_cost`, `provisional_total_revenue`, `provisional_overall_cm_pct`, `saved_additional_cost`, `saved_cost_items` only if supported inputs are valid. Official `total_cost` and quote status remain blocked. For incomplete committed save metadata, provisional overall totals are withheld.
