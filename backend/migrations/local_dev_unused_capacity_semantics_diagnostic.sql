/*
  READ-ONLY — unused_capacity_covered semantics diagnostic (PriceTrack_Dev).
  Yes = cost on available (committed) hours under corrected contract.
*/
SET NOCOUNT ON;
IF DB_NAME() <> N'PriceTrack_Dev' RETURN;

SELECT
    COUNT_BIG(*) AS draft_resources,
    SUM(CASE WHEN unused_capacity_covered = 1 AND billability_pct < 1 THEN 1 ELSE 0 END) AS covered_yes_partial_billability,
    SUM(CASE WHEN unused_capacity_covered = 0 AND billability_pct < 1 THEN 1 ELSE 0 END) AS covered_no_partial_billability,
    SUM(CASE WHEN unused_capacity_covered IS NULL THEN 1 ELSE 0 END) AS coverage_null
FROM pt.draft_resource;

SELECT TOP 50
    dr.draft_resource_id,
    dr.delivery_side,
    dr.billability_pct,
    dr.unused_capacity_covered,
  dr.effective_cost_rate,
    pc.case_id
FROM pt.draft_resource dr
INNER JOIN pt.working_draft wd ON wd.draft_id = dr.draft_id
INNER JOIN pt.pricing_case pc ON pc.case_id = wd.case_id
WHERE dr.billability_pct < 1
ORDER BY dr.unused_capacity_covered, dr.delivery_side;

SELECT COUNT_BIG(*) AS scenario_resources
FROM pt.scenario_resource
WHERE billability_pct < 1;