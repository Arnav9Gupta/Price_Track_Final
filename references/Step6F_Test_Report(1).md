# Step 6F migrated-contract test results

| Run | Passed | Failed | Skipped |
|---|---:|---:|---:|
| Unchanged latest ZIP baseline | 98 | 0 | 15 |
| Final safe offline regression | 98 | 0 | 15 |

No redundant resource-CRUD or formula test suite was added. The eight existing fundamental Step 6F functions were updated for the migrated contract:
1. Lossless snapshot fidelity for every resource field, exact whitespace/provenance, captured revision, duplicate prevention, saved-only costs and generated repository SQL containing all 11 new columns.
2. Save-without-Apply, optional-field retention, and rejection of original-rate/provenance changes.
3. Successful Apply: existing resource identity/baselines preserved; removed and new resources handled; committed costs updated; staged/unrelated data retained; scenario-vs-current lineage matching. The content hash is checked against changes to all resource fields, cost inputs, assumptions and catalogue, with ordering invariance. Repository SQL is checked for scoped resource deletion and absence of staged-cost SET clauses.
4. Scenario-specific provisional previews remain unchanged after Current Draft edits; financial deltas are available without introducing FX or formulas. Unsupported currency/bench/discount inputs remain visible but block monetary figures.
5. Retrieval/edit persistence and null/unsupported legacy snapshot guards.
6. Base, applied-snapshot and Current Draft lifecycle protection.
7. Authorization/cross-case isolation plus TestClient create/save/view/compare/successful Apply; applied deletion and locked drafts are rejected.
8. Coordinated competing saves and Apply requests, stale content rejection without timestamp changes, and rollback of resources, costs, applied metadata and audit intent after an injected failure.

All other existing tests and their security assertions are byte-for-byte preserved. The 15 skipped tests are existing SQL Server tests with opt-ins unset; none were counted as passed. No live database write was executed. Prior reported local transaction results remain user-reported, not rerun here.

Runtime used here: Python 3.12.14 with pure Python pytest/SQLAlchemy dependencies from the supplied project environment; Windows compiled binaries and local credentials were not used. Python 3.13 source syntax compilation also passes. Re-run tests under the supported Windows Python 3.13 environment before local acceptance. Two pre-existing dependency deprecation warnings remain (pytest plugin/Starlette TestClient).

Command from backend: PYTHONPATH=src:/tmp/step6f-testdeps python -m pytest tests -q. Memory-store concurrency and rollback plus SQL statement inspection are offline evidence; actual SQL Server persistence, lock behavior, deadlocks and FK outcomes remain NOT RUN / integration acceptance pending. The Project Track elevated-Windows-principal exception is unchanged.
