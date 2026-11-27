# Step 6G database mapping and migration review

The attached `PriceTrack_Table_Dictionary.xlsx` is a logical design, not a deployment catalog. No new DDL or live SQL was executed. Existing `ScenarioRepository.current_state` selects explicit Working Draft business columns and full resources/costs/catalog under SQL Server locks; save metadata is absent from this read and thus excluded from `current_revision`.

| Area | Expected deployed columns | Implementation | Evidence gap |
|---|---|---|---|
| Save Draft | `pt.working_draft.saved_at datetime2`, `saved_by uniqueidentifier`, `saved_revision nvarchar(64)` | Runtime `sys.columns` type/width gate; atomic conditional UPDATE | User reports prepared but supplied DDL/catalog result absent; Windows live test required. |
| Version source | `pt.pricing_version.source_draft_id uniqueidentifier`, `captured_draft_revision nvarchar(64)` | Persist blocked | User reports added; verify nullability, FK, index, version allocation/immutability. |
| Resource snapshot | `pt.version_resource` original/effective rates and source ref | Frozen candidate only | Verify deployed columns and precision/FKs. |
| Committed costs | `pt.version_additional_cost` quantity/unit/months/total/saved metadata | Candidate excludes staged values | Verify target and all business cost categories. |
| Financial | `pt.version_financial_result` totals, GM, CM and calculator revision | Existing Step 6E provisional result retained | Dictionary monetary totals NOT NULL; no verified status/blocker storage or final GM. |
| Approval | request/step/decision/event/outbox | No writes | Approval states, FKs, unique active request constraints, dedupe key and locks unverified. |

**Reviewed additive migration candidates only, not SQL to execute:** if absent, add nullable `source_draft_id uniqueidentifier` and `captured_draft_revision nvarchar(64)` to version header, then backfill/validate before NOT NULL or unique constraints. Add a version financial status/blocker representation only if business rules permit a non-submittable provisional version; do not loosen NOT NULL monetary constraints without an approved alternative. Verify/save `saved_at datetime2(3)`, `saved_by uniqueidentifier`, `saved_revision nvarchar(64)` as deployed. Propose an appropriate unique index for case/version number and another for an active request once real DDL and existing data are reviewed. No migration was made.
