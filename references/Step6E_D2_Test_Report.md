# Step 6E-D2 — Test report

| Category | Result |
|---|---|
| Existing source-only baseline | 43 passed, 15 skipped |
| New test cases | 9 passed |
| Final source-only suite | 52 passed, 0 failed, 15 skipped |
| Live SQL Server tests | Not run (opt-in disabled) |
| Workbook parity | Two pre-existing cached-value vectors exercised by new reference-row tests; workbook was not recalculated |
| Target Windows Python 3.13 | Not run here; user must validate locally |

New tests cover cached onshore/offshore workbook reference rows, separate regional totals and CM, empty region, zero billability, invalid target CM (2 cases), invalid side, and float-rate rejection. Existing Step 6B–6E tests retained. Financial totals in the API remain blocked.
