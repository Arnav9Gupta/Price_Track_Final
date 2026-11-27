# Step 6E-D7 — Test report

Run in available Python environment from extracted backend with `PYTHONPATH=src python -m pytest tests -q`.

**82 passed, 0 failed, 15 skipped**. Six new tests cover regional cost/revenue, bench calculation, missing effective rate, missing FX, unknown currency, missing coverage and empty resources (including a combined scenario). Existing tests preserved. No live database writes performed. Local Windows Python 3.13 and SQL Server execution remain to be verified.

The suite validates the provisional calculation path, not the completeness of a project quote. The 15 skipped integration tests require separate opt-in and should remain disabled for local regression.
