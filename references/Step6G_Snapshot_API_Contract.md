# Step 6G snapshot API and service contract

**No public snapshot, Submit or Approve endpoint is enabled.** Existing routes remain unchanged. `SnapshotPreparationService(session, principal).prepare(case_id, expected_revision)` opens a Price Track transaction, applies the existing case creator restriction through `ResourceService.scope`, reads the locked persisted input graph via `ScenarioRepository.current_state`, recomputes Step 6F's content revision and returns a frozen `SnapshotCandidate`. The method reads Price Track only; it does not query or write Project Tracker.

Candidate fields: `case_id`, `source_draft_id`, `source_revision`, optional *unassigned* `version_number`, `captured_at`, `captured_by`, `assumptions`, `resources`, `committed_costs`, `financial_preview`, `blockers`, `persistable=False`. A candidate is an internal preparation result, not a pricing version or approved snapshot. The preview status remains blocked; absent monetary values remain null. `persist(candidate)` returns HTTP 409 before any SQL DML.

A future explicit capture API requires verified Save Draft state, complete deployed version DDL, unique version allocation and content revision storage, final/provisional result rules and an authorized transactional persistence repository. Scenario Create/Save/Apply never call snapshot preparation or create pricing versions.
