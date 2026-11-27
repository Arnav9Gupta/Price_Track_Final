# Step 6F API — full snapshot contract

The existing routes, authentication dependency and temporary case-creator/scenario-creator policy are unchanged. Base scenarios remain read-only/protected. Current Draft is not a saved/deletable scenario.

| Method | Path suffix under /pricing-cases/{case_id}/scenarios | Result |
|---|---|---|
| GET | (empty) | Active visible scenario headers. |
| POST | (empty) | 201: lossless Current Draft capture with optional resource_overrides, without Apply. |
| GET | /{scenario_id} | Full snapshot, revision, captured/current draft revisions, stale flag, financial assumptions and provisional preview. |
| PATCH | /{scenario_id} | Explicitly persist a full replacement of supported scenario resources/costs. |
| POST | /{scenario_id}/save | Same atomic persistence contract as PATCH; never applies. |
| GET | /compare?left=current&right={UUID} | Read-only side-by-side comparison; UUID selectors must belong to this case. |
| POST | /{scenario_id}/apply | 200: explicit atomic Apply, or a conflict with no committed changes. |
| DELETE | /{scenario_id} | 204: eligible soft deletion; body requires expected_revision. |

Create example:
```json
{"scenario_name":"Alternative staffing","resource_overrides":{"EXISTING_DRAFT_RESOURCE_UUID":{"people":"2.5","effective_price_rate":"120"}}}
```
Creation copies all resource metadata and original/effective rates, source provenance, per-resource currency and source_draft_resource_id. Original/source fields cannot be supplied as overrides. Financial assumptions are copied from the persisted draft without defaults: hours_per_month, bench_loading_pct, discount_pct, currency_code, calculation_revision. Nullable original rates and missing currency remain null; there is no baseline or FX fallback.

Save example (use actual IDs/revision from GET):
```json
{"scenario_name":"Alternative saved","expected_revision":"64_HEX_DIGITS_FROM_GET","resources":[{"scenario_resource_id":"EXISTING_SCENARIO_RESOURCE_UUID","delivery_side":"Onshore","role_ref":"Engineer","people":"3","months":"6","billability_pct":"0.8","unused_capacity_covered":false,"effective_cost_rate":"50","effective_price_rate":"100"}],"additional_costs":[]}
```
Existing line IDs must belong to the selected scenario. Omitted optional fields on retained lines are preserved. Original rates, source_draft_resource_id and rate_source_ref are immutable; explicit conflicting edits return 422. Other supported resource fields, including metadata/currency, may be explicitly edited or cleared when nullable. For a new line omit scenario_resource_id; lineage/original rates/provenance must be null. Removed lines are removed from this snapshot. Additional Costs is a full replacement of the approved four-type saved-cost snapshot: cost_type_id, quantity, unit_cost, months. Unsaved Current Draft costs are never implicitly committed. Neither PATCH nor Save touches Current Draft or approval/version tables.

Apply request:
```json
{"expected_revision":"SCENARIO_REVISION_FROM_GET"}
```
Apply compares this scenario revision AND the immutable captured_draft_revision with a freshly calculated locked Current Draft content hash. Response contains status=applied, case_id, draft_id, scenario_id, current_draft_revision and resource_ids. Existing draft resource IDs remain stable via source lineage. New lines receive deterministic target UUIDs. Successful Apply does not rebase the saved capture: a repeat Apply normally returns STALE_CURRENT_DRAFT, and the scenario GET shows stale=true after the draft changes. To review newer inputs, capture a fresh scenario; do not overwrite revision tokens or clear source data. Duplicate-equivalent snapshots return 409; stale captures are not silently refreshed just to bypass this rule.

The Current Draft revision covers persisted assumptions (including vertical/status/applied reference), every resource input, all staged/committed Additional Cost rows and the cost catalogue. It excludes the draft's updated_at-only bookkeeping and does not rely on timestamps; cost save metadata is conservatively included. Changes followed by exact content restoration may reproduce the same digest, as expected for content revisions.

Apply updates only the selected draft's resources and committed approved cost inputs, plus applied_scenario_id/updated_at and an audit event. It preserves staged cost inputs and other cost categories. Financial assumptions themselves are not overwritten: saved/current mismatch is a 409. Vertical is not scenario-editable because no vertical snapshot column exists; it remains unchanged, is hashed for staleness, and projected GM remains blocked by Step 6E.

financial_preview reuses Step 6E with saved hours, effective rates, per-resource currency, unused capacity and saved costs. No Current Draft fallback is used for a saved preview. It remains provisional/blocked where Step 6E requires it. Legacy/incomplete snapshots return null preview plus explicit blockers and cannot be edited/applied. No final quote, FX, floor, achieved GM or new rounding policy is invented. Non-USD reporting, unsupported bench settings or non-zero discounts are retained but suppress unsupported monetary outputs.

Comparison matches source lineage, or the deterministic target identity of new full-contract lines; it never guesses by role/index. Financial differences are right minus left for available provisional values; unavailable operands yield null differences. Per-line shared-engine financial IDs use scenario_resource_id for saved previews under the historical draft_resource_id response field; these are preview line identities, not a claim that unapplied draft records exist.

All Decimal API values serialize as strings. 401/403 enforce authentication/scope; 404 handles absent/cross-case rows; 409 handles staleness, protected lifecycle, incomplete contracts, duplicates and FK conflicts; 422 handles bad input/immutable-field edits; 503 handles unavailable database dependencies. Exception details and credentials are not returned.
