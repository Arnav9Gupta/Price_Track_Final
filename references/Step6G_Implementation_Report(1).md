# Step 6G implementation report

The latest `Price_Track_Final (7).zip` is the codebase used. The request names `Margin Calculator_new 1(8).xlsx`, while the attachment is `(2).xlsx`; its Governance sheet contains the four stated routes and threshold cells ($250,000, $1,000,000, 0.5). This filename discrepancy remains to be confirmed.

**Implemented:** `repositories/governance.py` selects effective governance windows and their configured bands/approvers, explicitly excluding synthetic 9001; 9002 stays future-effective. `services/governance.py` selects exactly one matching route from persisted values and blocks missing or ambiguous revenue/GM or reviewer sequencing. Two offline tests cover route boundaries and unsafe ambiguity. No thresholds or reviewer identities are embedded in rule selection.

**Blocked:** immutable version creation, Submit, approval decisions, resubmission, approval history API, audit/outbox writes and the remaining seven approval test categories. The logical dictionary does not establish deployed approval constraints or a version-to-draft revision, Step 6E output is provisional and may not supply achieved GM, principal authentication is not configured for real users, and reviewer role-to-identity mappings/approval order remain unavailable. Selecting 9002 would require explicit approved activation; code does not do so. No dummy approvers, CM-for-GM substitution or approval write routes were introduced.

No schema, Project Track database, frontend, auth settings, existing routes or existing source files changed. No live SQL Server reads/writes or real email deliveries were performed. Step 6G is partially implemented, not ready for approval operations.
