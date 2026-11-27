# Step 6G tests

Offline suite executed once after implementation: `PYTHONPATH=src:/tmp/step6f-testdeps python -m pytest tests -q` from `backend/` using local Python 3.12. **100 passed, 0 failed, 17 skipped; two third-party deprecation warnings.** The baseline in the request was 98 passed, 15 skipped; the latest ZIP contains two extra opted-out SQL tests. Two new governance tests passed. No live SQL Server test was executed here.

| Required test category | Status | Evidence |
|---|---|---|
| 1 Submission/snapshot | Blocked | Missing verified revision link/save contract. |
| 2 Governance/boundaries | Partial: 2 passed | Data-driven middle-revenue boundaries and fail-closed exact-50% ambiguity; actual SQL rows unavailable. |
| 3 State transitions | Blocked | Actual statuses/constraints absent. |
| 4 Reviewer authorization | Blocked | Real reviewer identity contract absent. |
| 5 Reject/changes/resubmit | Blocked | No safe submission. |
| 6 Stale/concurrent review | Blocked | Immutable submit revision/SQL constraints absent. |
| 7 Audit/outbox transaction | Blocked | No approval writes or outbox contract. |
| 8 End-to-end lifecycle | Blocked | Prerequisite approval actions unavailable. |

17 integration SQL tests were skipped, not counted as passed. The user-reported two previously successful live Step 6F tests were not rerun. Windows Python 3.13 and actual governance SQL queries remain untested.
