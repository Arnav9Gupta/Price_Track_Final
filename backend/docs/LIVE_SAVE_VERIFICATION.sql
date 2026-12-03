-- Read-only SSMS checks for Additional Costs Save isolation (per case).
-- Replace @case_id after resolving from pt.pricing_case.proposal_number.

DECLARE @case_id UNIQUEIDENTIFIER = '00000000-0000-0000-0000-000000000000';

SELECT pc.proposal_number, pc.case_status, wd.draft_status, wd.draft_id, wd.saved_at, wd.saved_revision
FROM pt.pricing_case pc
JOIN pt.working_draft wd ON wd.case_id = pc.case_id
WHERE pc.case_id = @case_id;

SELECT version_number, version_status, version_id, captured_draft_revision
FROM pt.pricing_version
WHERE case_id = @case_id
ORDER BY version_number;

-- Saved Calculation (durable): revision metadata on working_draft; financial preview on case_event.
SELECT wd.saved_revision, wd.saved_at,
       ce.event_type, ce.occurred_at,
       JSON_VALUE(ce.details_json, '$.saved_revision') AS event_saved_revision
FROM pt.working_draft wd
LEFT JOIN pt.case_event ce ON ce.case_id = wd.case_id
  AND ce.event_type = N'DraftRevisionSaved'
  AND JSON_VALUE(ce.details_json, '$.saved_revision') = wd.saved_revision
WHERE wd.case_id = @case_id;

-- Snapshot resource rates BEFORE section Additional Costs Save (note effective_cost_rate / effective_price_rate).
SELECT dr.delivery_side, dr.role_ref, dr.effective_cost_rate, dr.effective_price_rate, dr.updated_at
FROM pt.draft_resource dr
JOIN pt.working_draft wd ON wd.draft_id = dr.draft_id
WHERE wd.case_id = @case_id
ORDER BY dr.delivery_side, dr.draft_resource_id;

-- Committed additional costs only (expected to change after section Save).
SELECT t.cost_code, c.committed_quantity, c.committed_unit_cost, c.committed_months, c.saved_at
FROM pt.draft_additional_cost c
JOIN pt.additional_cost_type t ON t.cost_type_id = c.cost_type_id
JOIN pt.working_draft wd ON wd.draft_id = c.draft_id
WHERE wd.case_id = @case_id
ORDER BY t.display_order;

-- Historical version rows must be unchanged after section Save (compare version_number snapshots).
SELECT pv.version_number, pv.version_status, COUNT_BIG(vr.version_resource_id) AS resource_rows
FROM pt.pricing_version pv
LEFT JOIN pt.version_resource vr ON vr.version_id = pv.version_id
WHERE pv.case_id = @case_id
GROUP BY pv.version_number, pv.version_status
ORDER BY pv.version_number;