# Step 6F post-migration database mapping

Authoritative code: attached Price_Track_Final (4).zip. Column contract: user's complete SQL Server catalogue output (40 rows for the three scenario tables), supplied after additive migration verification. The code does not execute or generate a migration.

| Verified new field | SQL type | Nullability | Use |
|---|---|---|---|
| pt.pricing_scenario.captured_draft_revision | nvarchar(64), 128 bytes | NULL | 64-character SHA-256 of persisted Current Draft inputs. |
| pt.pricing_scenario.snapshot_contract_version | int | NULL | New application snapshots use integer 1; null/unknown versions remain legacy. |
| pt.scenario_resource.source_draft_resource_id | uniqueidentifier | NULL | Immutable existing-resource lineage; null for new scenario-only lines. |
| pt.scenario_resource.original_cost_rate | decimal(19,6) | NULL | Original cost snapshot, distinct from effective cost_rate. |
| pt.scenario_resource.original_price_rate | decimal(19,6) | NULL | Original price snapshot, distinct from effective price_rate. |
| pt.scenario_resource.rate_source_ref | nvarchar(256), 512 bytes | NULL | Immutable source provenance. |
| pt.scenario_resource.experience_snapshot | nvarchar(128) | NULL | Exact resource metadata. |
| pt.scenario_resource.location_type | nvarchar(24) | NULL | Exact resource metadata. |
| pt.scenario_resource.notes | nvarchar(1000) | NULL | Exact text, including persisted whitespace. |
| pt.scenario_resource.rate_currency | nvarchar(3) | NULL | Per-resource currency; never inferred. |
| pt.scenario_result.hours_per_month | decimal(9,2) | NULL | Saved period assumption; required for a complete new snapshot. |

Existing fields retained: pricing_scenario scenario_id/case_id/draft_id/name/kind/input_fingerprint/creator/timestamps; scenario_resource identity, role, side, people/months decimal(9,2), billability decimal(7,4), unused-capacity bit, effective rates via cost_rate/price_rate decimal(19,6); scenario_result bench_loading_pct, discount_pct, currency_code, calculation_revision and calculated_at. Derived cached result columns remain nullable and are invalidated on edits, not populated with invented final quote values.

Scenario costs retain cost_type_id and exact quantity/unit_cost/months. Current Draft input source is pt.working_draft + all 17 pt.draft_resource columns + all pt.draft_additional_cost persisted fields. The revision also covers the seven cost catalogue fields used by the existing schema. Current Draft vertical is not copied into an invented field or used as a saved GM factor; Apply leaves it unchanged and rejects intervening changes through the revision.

Apply DML is limited to pt.draft_resource, committed fields/save metadata on pt.draft_additional_cost, applied_scenario_id/updated_at on pt.working_draft, and ScenarioApplied in pt.case_event. Resource updates preserve original fields and IDs; additions have null original/provenance inputs; removals are scoped by draft_id plus exact resource ID. Original/provenance equality is verified before updates. Cascading FK delete actions cause a conservative conflict before removal; ordinary protected dependencies reject via the existing constraints and roll back.

Only the same four approved PT5B_1..PT5B_4 cost types used by Step 6E are captured/editable/applied. Staged-only rows are excluded. On Apply, existing staged fields are left intact; omitted snapshot types have committed fields/save metadata cleared without deleting their rows; other catalogue categories are untouched. A new committed row is inserted only if the selected type has no draft row. Quantity*unit_cost*months must fit decimal(19,4) exactly; no SQL rounding is allowed to change a saved total. Inactive/unavailable selected types cause a conflict.

The filtered scenario fingerprint uniqueness constraint and existing draft/cost/resource FKs remain unchanged. No Project Track query or write is added. No pricing versions/approvals are created. Modification history remains derived from existing case_event JSON, not an invented modified_at column. No backfill or automatic promotion of legacy scenarios occurs.
