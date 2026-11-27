# Step 6G API contract

`GET /pricing-cases/{case_id}/draft/revision`: authenticated, creator-scoped, read-only content revision; returns `{draft_id, current_revision}`.

`POST /pricing-cases/{case_id}/draft/save`: authenticated, creator-scoped; body `{ "expected_revision": "<64 hex SHA-256>" }`; returns `{draft_id, saved_revision, saved_at, saved_by}`. Existing `pricing:create` permission is not silently expanded; ownership uses existing `ResourceService.scope`. Invalid revision format 422, inaccessible case 404 or 403, stale/noneditable/unverified deployed columns 409, DB failure 503. Transaction owns commit/rollback. The response does not claim that financial results are approved.

Approval submission, snapshot persistence, decision and resubmission endpoints remain **unregistered** until an immutable persisted snapshot, active approved governance configuration and actual authenticated reviewer permissions can be verified. No scenario operation calls Save Draft automatically; no approval or email is triggered by saving a draft.
