/*
  READ-ONLY — PT5A-2026-0001 / pricing case inspection for Base Scenario completeness.
  Run in SSMS against PriceTrack_Dev. No DML.
*/
SET NOCOUNT ON;
IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    RAISERROR(N'Run only on PriceTrack_Dev', 16, 1);
    RETURN;
END;

DECLARE @case_id uniqueidentifier;
SELECT TOP (1) @case_id = case_id
FROM pt.pricing_case
WHERE opportunity_id IN (
    SELECT opportunity_id FROM pt.opportunity WHERE proposal_number = N'PT5A-2026-0001'
       OR name LIKE N'%PT5A-2026-0001%'
);

SELECT @case_id AS case_id;

SELECT version_number, version_status, version_id, approved_at
FROM pt.pricing_version
WHERE case_id = @case_id
ORDER BY version_number;

SELECT ps.scenario_id, ps.scenario_name, ps.scenario_kind, ps.created_at, ps.captured_draft_revision,
       ps.snapshot_contract_version, ps.input_fingerprint, ps.draft_id, ps.deleted_at
FROM pt.pricing_scenario ps
WHERE ps.case_id = @case_id
ORDER BY ps.created_at, ps.scenario_id;

SELECT COUNT(*) AS scenario_resource_rows, sr.scenario_id
FROM pt.scenario_resource sr
INNER JOIN pt.pricing_scenario ps ON ps.scenario_id = sr.scenario_id AND ps.case_id = @case_id
GROUP BY sr.scenario_id;

SELECT sr.scenario_id, sr.bench_loading_pct, sr.discount_pct, sr.hours_per_month,
       sr.total_cost, sr.total_revenue, sr.cm_pct,
       sr.is_renewal_snapshot, sr.cola_fraction_snapshot, sr.project_vertical_snapshot
FROM pt.scenario_result sr
INNER JOIN pt.pricing_scenario ps ON ps.scenario_id = sr.scenario_id AND ps.case_id = @case_id;

SELECT wd.draft_id, wd.draft_status, wd.saved_at, wd.saved_revision, wd.bench_loading_pct, wd.updated_at
FROM pt.working_draft wd
WHERE wd.case_id = @case_id;