# Step 6G pending-work readiness

**Save Draft implemented, pending live schema/SQL Server acceptance. Approval backend remains blocked.** Creator-only Save Draft uses current Step 6F content hash and persists three prepared metadata columns only after runtime catalog verification. Existing snapshot candidate remains non-persistable. No submission, decisions or approval notification writes are exposed.

Needed before P2: actual `pt` CREATE TABLE/catalog export for version/header/children/financial result with confirmed source draft and captured revision columns, saved draft columns, status values and unique indexes. Clarify whether approved non-submittable provisional pricing versions may exist, or obtain final financial results with achieved GM and approved rounding/FX. Preserve decimals and nulls.

Needed before P3–P6: explicitly activate an approved governance version in a separate authorized process (never auto-activate 9002 or use synthetic 9001), set approval permission definitions/grants and leadership reviewer mapping, verify role-to-user selection and stage statuses, define audit/outbox/notification dedupe semantics and run separately authorized live concurrency/rollback tests. Stop before Step 6H.
