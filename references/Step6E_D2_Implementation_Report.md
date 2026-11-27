# Step 6E-D2 — Implementation report

## Scope and evidence
Source: `backend (4)(1).zip`; reference: `Margin Calculator_new 1(6).xlsx`, Step6E-D1 financial rules/mapping/open decisions/checklist. Excel formulas checked: `Revenue & Cost_Onshore!L9/M9/L29/M29`, `Revenue & Cost_Offshore !L9/M9/L29/M29`, `Margin_Summary!E6/E7`.

## Changes
- Added `src/price_track/calculations/reference_totals.py` containing pure, explicit-input workbook reference row and regional aggregation calculations. Cost = billable hours × supplied workbook cost rate; target-derived revenue = cost/(1−supplied target CM); regional totals are summed without rounding; regional CM undefined when revenue is zero.
- Added `tests/unit/test_reference_totals.py` with cached workbook vectors, regional arithmetic, zero/empty handling, invalid target CM, invalid delivery side, and float rejection.
- Preserved all existing backend source, routers, financial preview blocked contract, authentication, SQL repositories and tests unchanged. **These reference functions are not wired into live FinancialPreview or used to issue quotes.**

## Execution
Ran `PYTHONPATH=src python -m pytest tests -q` in the extracted source-only backend on the available Linux Python environment: **52 passed, 0 failed, 15 skipped**. The source ZIP baseline had 43 passed/15 skipped; nine new parametrized test cases passed. No database connection or write was executed. Local Windows Python 3.13 validation remains required. Workbook comparisons use existing cached Excel fixtures, not recalculated workbook results.

## Unresolved decision gates
FIN-01 revenue mode; FIN-02/03 unused capacity and bench; FIN-04/12 rate source, FX and rounding; FIN-05/10/18 saved Additional Costs and IP; FIN-06 fixed overhead; FIN-07/08/15 projected GM factors and vertical mapping; FIN-11 error semantics; FIN-13/14 authorization and concurrency; FIN-16 Project Track database-level read-only identity. None are implicitly approved by permission to use the workbook.

## Local verification (PowerShell from backend)
```powershell
$env:RUN_LOCAL_SQL_INTEGRATION='0'
$env:RUN_CASE_TRANSACTION_TESTS='0'
$env:RUN_RESOURCE_TRANSACTION_TESTS='0'
$env:RESOURCE_TEST_WRITES_APPROVED='NO'
$env:RESOURCE_TEST_BACKUP_VERIFIED='NO'
.\.venv\Scripts\python.exe -m pytest tests -q
```
Expected with matching dependencies: **52 passed, 15 skipped**. Do not enable live writes. Do not proceed to Step 6F or treat the blocked preview as a complete quote.
