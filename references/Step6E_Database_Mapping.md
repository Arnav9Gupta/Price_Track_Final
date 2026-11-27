# Step 6E — Database Mapping

Inputs: pt.working_draft.draft_id/case_id/hours_per_month; pt.pricing_case.created_by for existing creator-only scope; pt.draft_resource draft_resource_id, people, months, delivery_side, billability_pct and effective rates for missing-input diagnostics. Original rates are preserved. No baseline fallback or FX conversion is implemented. No Project Track connection is used by the preview.

Existing pt.draft_additional_cost has staged and committed values and saved_at; persistence alone does not prove financial inclusion. Supplied workflow now names four categories versus the existing seven-category catalogue: mapping, allocation and IP overlap need approval. No costs are included until settled; overall financial totals stay null. No database fields added. No financial_result snapshots are written.

The preview reads using a local session transaction, not a guaranteed snapshot-isolation contract. Concurrent edits can affect preview consistency; version/concurrency policy FIN-14 remains open before certified financial output.
