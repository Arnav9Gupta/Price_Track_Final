/*
  Read-only: inspect working-draft effective rates vs Pricing Master for Renewal cases.
  Run in SSMS against PriceTrack_Dev. Do not execute UPDATE/INSERT from this script.
*/
SET NOCOUNT ON;

DECLARE @OpportunityId NVARCHAR(64) = N'PT5A-2026-0003';

SELECT pc.case_id, pc.opportunity_id, pc.contract_end_date, wd.draft_id, wd.draft_status
FROM pt.pricing_case AS pc
INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
WHERE pc.opportunity_id = @OpportunityId;

SELECT dr.draft_resource_id,
       dr.delivery_side,
       dr.category_snapshot,
       dr.role_ref,
       dr.experience_snapshot,
       dr.effective_cost_rate,
       dr.effective_price_rate,
       dr.rate_source_ref,
       dr.rate_currency
FROM pt.draft_resource AS dr
INNER JOIN pt.working_draft AS wd ON wd.draft_id = dr.draft_id
INNER JOIN pt.pricing_case AS pc ON pc.case_id = wd.case_id
WHERE pc.opportunity_id = @OpportunityId
ORDER BY dr.delivery_side, dr.category_snapshot, dr.role_ref;

SELECT TOP (20) m.delivery_side,
       m.category_snapshot,
       m.role_ref,
       m.experience_snapshot,
       m.cost_per_hour,
       m.price_per_hour
FROM pt.master_cost_rate AS m
WHERE m.category_snapshot = N'Analytics'
  AND m.role_ref LIKE N'%Analyst%';