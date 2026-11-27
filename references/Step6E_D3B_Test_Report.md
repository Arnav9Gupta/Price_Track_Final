# Step 6E-D3B Test Report

- Full non-writing suite: **64 passed, 0 failed, 15 skipped**.
- New module: `tests/unit/test_d3b_reference_policy.py`; **12 passed**.
- Existing baseline: 52 passed, 15 skipped, as previously reported.
- Coverage added: workbook-reference regional/project cost and target revenue, zero-revenue undefined CM, 0/80/100% billability, explicit price-rate comparison, negative/float/NaN rejection, Decimal precision.
- Cached workbook parity tests remain in the existing suite; this work did **not** recalculate the Excel workbook or certify all workbook formulas.
- All live integration tests intentionally skipped; no database writes performed.
- Windows verification command from backend: `\.venv\Scripts\python.exe -m pytest tests -q` with live flags disabled.
