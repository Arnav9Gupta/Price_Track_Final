# Step 6E — Test Report

Final non-writing suite: 41 passed, 0 failed, 15 skipped, 2 dependency deprecation warnings. Eight new tests cover two cached workbook vectors, three billability boundaries, blocked empty summary, CM/invalid-rate boundaries and authentication/route registration. All existing test files are preserved. Live SQL tests including six resource transaction scenarios skipped with opt-in disabled; prior local results remain user-reported.

Tests ran on Python 3.12 in this environment using pure Python dependencies recovered from earlier supplied packages. Target Python 3.13 Windows runtime needs rerun. Workbook cached results, not Excel recalculation, supply parity expectations. SQL persistence, snapshot consistency, broad authorized API/error tests, saved-cost allocation, projected GM parity and rounding policy remain blocked/unverified. No live write executed.
