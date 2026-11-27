# Step 6G snapshot database mapping and gaps

Source: `PriceTrack_Table_Dictionary.xlsx` Column Dictionary/Constraints/Foreign Keys sheets (proposed, not deployed), existing backend SQL and Step 6F scenario state. `Project Track Sandbox Schema.sql` describes dbo only. No authoritative deployed PriceTrack_Dev CREATE TABLE for version tables is supplied, and no SQL Server query was executed.

| Input | Candidate target in proposed dictionary | Status |
|---|---|---|
| `pt.working_draft.draft_id`, `pt.pricing_case.case_id` | `pt.pricing_version.case_id` | Dictionary has no `source_draft_id`; cannot persist lineage. |
| Deterministic `current_revision(state)` | None listed on `pt.pricing_version` | Missing captured source revision; cannot certify stale/duplicate submit. |
| Currency, hours, bench, discount, calc revision | `pt.pricing_version` like-named fields | Proposed only; supported for preparation from draft. |
| `pt.draft_resource` role, side, effort, rates, originals, provenance, currency, notes | `pt.version_resource` proposed fields | Candidate value mapping, deployed columns/precision/constraints unverified. |
| `pt.draft_additional_cost.committed_*`, `saved_by`, `saved_at` | `pt.version_additional_cost` proposed fields | Only saved committed rows in approved cost codes PT5B_1–4; staged fields excluded. Other cost categories retain their own existing business rule, unresolved for version snapshots. |
| Step 6E financial preview | `pt.version_financial_result` monetary, CM and GM columns | Financial result target has NOT NULL totals; Step 6E may block totals and GM; no provisional status/blocker fields in dictionary. Never write missing values as zero or CM as GM. |
| Actor/time/version number | `submitted_by`,`submitted_at`,`version_number` on proposed header | Candidate capture is not a submission; allocation/unique index and actor semantics need confirmation. |

Smallest additive proposal **subject to actual deployed DDL**: add `source_draft_id uniqueidentifier NULL` and `captured_draft_revision nvarchar(64) NULL` to version header with verified FK/uniqueness policy; add a durable Save Draft marker/revision if none exists; add explicit `financial_status`/blocker representation only if provisional non-submittable versions are approved and constraints permit nullable results. Verify version uniqueness and child referential integrity. No migration is supplied or run.
