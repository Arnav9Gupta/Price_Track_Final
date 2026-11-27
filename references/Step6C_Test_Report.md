# Test results and exceptions
Python compileall source syntax: PASS. Complete pytest regression invocation attempted: NOT RUN (pytest is unavailable in this execution environment). New API tests cover denied authentication, authenticated retrieval/list and invalid pagination/sorting; model tests require explicit draft assumptions. Existing permission tests are preserved unchanged.

Live SQL Server: NOT RUN; user-local databases cannot be reached here. Concurrent duplicate creation, SQL persistence in a new session, fault-injected rollback, authorized case creation and full filter behavior are NOT VERIFIED. These critical acceptance tests remain pending; this phase is not complete.

The uploaded archive contains cache/test metadata but no independently verified latest test transcript. The user's reported prior results are user-reported. Elevated Windows identity remains a known failed permission requirement; a SELECT-only repository cannot enforce database grants. No security test was weakened.
