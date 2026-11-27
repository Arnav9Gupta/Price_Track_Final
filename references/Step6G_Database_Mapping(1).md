# Step 6G database mapping

Sources: supplied `PriceTrack_Table_Dictionary.xlsx` (logical proposed columns and proposed FKs), `Project Track Sandbox Schema.sql` (`dbo` only), current backend SQL and user-provided verified facts for PriceTrack_Dev. The original Step 3/4 CREATE TABLE DDL and live `pt` catalog export for approval tables are not in the latest ZIP. No SQL was executed.

| Concern | Candidate table | Verified limitation |
|---|---|---|
| Draft | `pt.working_draft`; `pt.draft_resource`; `pt.draft_additional_cost` | Scenario code hashes persisted inputs; a durable Save Draft marker is not documented. |
| Immutable pricing snapshot | `pt.pricing_version`; `pt.version_resource`; `pt.version_additional_cost`; `pt.version_financial_result` | Dictionary has resource provenance and cost fields, but version lacks `draft_id` and captured content revision; deployed DDL not supplied. |
| Rule effective window | `pt.governance_version` | User verified 9002 / `6669B707-8726-4DB0-B3D3-119B4D74993C` is future-effective (9999-01-01); 9001 is a synthetic placeholder. Neither can be selected as active. |
| Revenue/GM route | `pt.governance_band` | Has `revenue_min/max`, `min/max_inclusive`, `gm_min/max`, `priority`. GM limits have no separate inclusive flags in dictionary; exact 50% may overlap two bands unless configured unambiguously. |
| Role route | `pt.governance_band_approver` | User confirms 13 saved rows. Roles, sequence and `approval_mode` values have not been supplied or verified. |
| Approval history | `pt.approval_request`; `pt.approval_step`; `pt.approval_decision` | Candidate tables, no verified deployed constraints, reviewer IDs or state codes. |
| Domain event/outbox | `pt.case_event`; `pt.notification_event` | Existing scenario event SQL verified; notification schema from logical dictionary only. No delivery contract. |

`GovernanceRepository` performs SELECTs from the proposed governance tables: it selects only effective windows, explicitly excludes synthetic version 9001, and never activates version 9002. Its SQL has not been run against SQL Server. `select_band` rejects missing, overlapping or ambiguous bands. `validate_approvers` requires explicit sequence and mode; values are not inferred. Neither component authorizes a review or computes GM.

**Candidate additive migration, subject to deployed catalog review:** persist `source_draft_id uniqueidentifier` and `captured_draft_revision nvarchar(64)` on `pt.pricing_version` or an equivalent immutable, uniquely linked submission record; add a durable draft save revision/marker if none exists. Verify unique indexes for one active submission per version and reviewer/stage decision concurrency, plus GM-bound inclusivity representation. No migration script has been executed or proposed as final.
