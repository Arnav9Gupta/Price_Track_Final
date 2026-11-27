# Completed migrated-contract Step 6F implementation

Starting source: latest uploaded Price_Track_Final (4).zip. Starting offline regression was reproduced at 98 passed/15 skipped. The user's subsequent 40-row catalogue output supplies the verified 11-column migration contract. New full snapshots use snapshot_contract_version=1; this is the new application format identifier, not a claimed migration default. All new columns remain nullable in SQL so existing rows remain safely legacy.

Updated only scenario schemas, repository, service and the affected eight-category Step 6F test file. FastAPI route definitions, main registration, authentication/configuration, Project Track access, resource CRUD, transaction context and Step 6E formula modules are unchanged.

Implemented:
- Lossless capture/retrieval/save of all resource inputs, including originals/effective rates, nullable provenance, exact text, per-resource currency and immutable lineage.
- Saved hours/month plus every existing scenario financial assumption. No default hours/rates/FX are introduced.
- Deterministic content revisions for the entire relevant persisted draft graph. Metadata-only draft updated_at is not the concurrency contract. Resource changes, additions/removals, staged or committed cost changes, financial assumptions, draft status and catalogue changes invalidate old captures.
- Explicit Apply within price_transaction: case/scenario authorization, editable draft, Saved eligibility, optimistic scenario token, supported/full contract, original provenance and lineage, captured/current content equality, and compatible financial assumptions are all checked before mutation.
- In-place updates for existing resources, deterministic IDs for new lines, scoped deletion for removed lines, and committed-cost upserts/clears without altering staged values or unrelated types. No financial assumption is silently overwritten. Applied reference/updated_at and the audit event commit with the resource/cost mutations.
- Current Draft and saved scenario comparisons by verified lineage; new scenario lines use the same deterministic identity planned by Apply. Numeric financial differences preserve nulls/blockers.
- Scenario-specific provisional finance calls the existing preview_inputs engine with saved inputs only. Source original rates remain comparison metadata; effective rates remain the engine inputs. Unsupported saved assumptions remain visible and block affected monetary outputs. The final quote, achieved GM, FX, fixed-overhead and rounding gaps remain explicit.

Concurrency/atomicity: the existing draft lock is retained. Full current resource/cost key ranges are read with UPDLOCK,HOLDLOCK before hashing and remain protected through the transaction. Scenario rows/children use transaction-held read locks; catalogue values are held stable. Competing saves check expected_revision after locking; competing Apply requests cannot both overwrite a changed draft. Original capture revisions never refresh merely because Save or Apply was invoked. All exceptions roll back, including audit failure after the resource/cost writes. Integrity/cascading-delete conflicts become sanitized 409 responses.

Legacy/Base lifecycle: Base stays read-only/protected and no automatic Base capture is invented. Missing/unknown contract version, missing hours/capture hash, malformed inputs or inconsistent fingerprints block editing/Apply and preview. Legacy rows remain retrievable, never cleared or silently upgraded. Full equivalent snapshots still deduplicate; incomplete Base snapshots cannot prove full-fidelity input equivalence.

No schema, frontend, seed data, production connection or live database was modified. Real SQL Server locking, persistence and rollback still require separately authorized integration verification. Offline tests model transactions and inspect repository SQL; they are not live database evidence.
