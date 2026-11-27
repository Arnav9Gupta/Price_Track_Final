# Step 6G reviewer preparation test report

Four focused tests added, exactly one for each requested category: TC-6G-AUTH-01 active non-revoked exact scope; AUTH-02 role alone versus explicit permission; AUTH-03 stage order and self-approval (also `resolve_band`); AUTH-04 missing leadership mapping and ambiguous candidate users. All use isolated fake repositories. The tests do not duplicate financial, scenario, or earlier rule-selection tests.

The first complete run found an incorrect test expectation for an active assignment in a different scope: the resolver correctly returned `SCOPE_MISMATCH`. The fixture was corrected. Final full safe offline suite: **104 passed, 0 failed, 17 skipped**, two third-party deprecation warnings. A targeted run after adding the `resolve_band` path passed **4/4**. Runtime here is Python 3.12; Windows Python 3.13 and live SQL Server integration were not run. All 17 SQL Server tests skipped and not counted as passes.

Blocked: actual permission grant resolution in `sandbox_project-track`, governance activation, live user authentication and reviewer decision integration. No live database reads or writes were run.
