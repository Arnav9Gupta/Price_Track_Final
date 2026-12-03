-- Read-only verification for Additional Costs-only Save vs resource isolation (PriceTrack_Dev)
-- Run BEFORE and AFTER browser test on the same case_id.

DECLARE @case_id uniqueidentifier = CAST(N'PASTE-CASE-UUID-HERE' AS uniqueidentifier);

SELECT N'working_draft' AS section, wd.draft_status, wd.saved_at, wd.saved_revision
FROM pt.working_draft AS wd
WHERE wd.case_id = @case_id;

SELECT N'draft_resource_rates' AS section,
       dr.delivery_side,
       dr.draft_resource_id,
       dr.effective_cost_rate,
       dr.effective_price_rate,
       dr.people,
       dr.months,
       dr.updated_at
FROM pt.draft_resource AS dr
INNER JOIN pt.working_draft AS wd ON wd.draft_id = dr.draft_id
WHERE wd.case_id = @case_id
ORDER BY dr.delivery_side, dr.draft_resource_id;

SELECT N'committed_additional_costs' AS section,
       dac.draft_cost_id,
       dac.cost_type_id,
       dac.committed_quantity,
       dac.committed_unit_cost,
       dac.committed_months,
       dac.committed_total_cost,
       dac.saved_at
FROM pt.draft_additional_cost AS dac
INNER JOIN pt.working_draft AS wd ON wd.draft_id = dac.draft_id
WHERE wd.case_id = @case_id
ORDER BY dac.draft_cost_id;