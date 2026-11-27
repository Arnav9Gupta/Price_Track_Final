# Step 6E-D8 — Non-writing test report

Command: `PYTHONPATH=src python -m pytest tests -q` from `backend/`.

Result: **90 passed, 15 skipped, 0 failed** in the available container Python environment. Prior D7 reference: 82 passed, 15 skipped. Eight added unit cases cover approved-category filtering, saved/unsaved separation, zero saved rows, partial metadata rejection, negative amount rejection, provisional overall CM and regional isolation, missing save evidence, bad save evidence and read-only SQL repository shape.

Not executed: local Windows Python 3.13 validation, SQL Server read-only comparison, live authenticated API request, atomic Save workflow verification and database-writing tests.
