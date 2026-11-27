# Step 6G API documentation

**No approval write routes registered.** Existing FastAPI routes are preserved. A saved scenario and scenario Apply never submit a pricing version. `GET /health`, case, resource, financial and scenario endpoints remain as delivered.

The approved workbook governance matrix is available for future read-only evaluation through `GovernanceRepository` and `select_band`; no HTTP route currently exposes this component because the deployed `pt` approval DDL, reviewer identity contract and achieved GM source are not verified. Proposed future case-scoped routes: submit, retrieve approval/history/pending assignments, approve, reject, request changes and resubmit. They must require the existing authenticated principal, real case-level access, an immutable snapshot revision, explicit action and transaction-scoped auditing. No authorization bypass or placeholder success response is available.
