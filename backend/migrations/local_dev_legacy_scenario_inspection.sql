/*
  READ-ONLY — legacy scenario completeness across PT5A proposals (PriceTrack_Dev).
*/
SET NOCOUNT ON;
IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    RAISERROR(N'Run only on PriceTrack_Dev', 16, 1);
    RETURN;
END;

DECLARE @proposals TABLE (proposal_number NVARCHAR(64) NOT NULL PRIMARY KEY);
INSERT INTO @proposals (proposal_number) VALUES
    (N'PT5A-2026-0001'), (N'PT5A-2026-0002'), (N'PT5A-2026-0003'), (N'PT5A-2026-0011');

SELECT pc.case_id, pc.proposal_number, ps.scenario_id, ps.scenario_name, ps.scenario_kind,
       ps.snapshot_contract_version, ps.captured_draft_revision, ps.created_at,
       sr.hours_per_month, sr.bench_loading_pct, sr.calculation_revision,
       sr.total_cost, sr.total_revenue, sr.cm_pct,
       sr.is_renewal_snapshot, sr.cola_fraction_snapshot, sr.project_vertical_snapshot,
       (SELECT COUNT(*) FROM pt.scenario_resource x WHERE x.scenario_id = ps.scenario_id) AS resource_rows,
       (SELECT COUNT(*) FROM pt.scenario_resource x WHERE x.scenario_id = ps.scenario_id AND x.source_draft_resource_id IS NOT NULL) AS lined_resources
FROM pt.pricing_case pc
INNER JOIN pt.pricing_scenario ps ON ps.case_id = pc.case_id AND ps.deleted_at IS NULL
INNER JOIN pt.scenario_result sr ON sr.scenario_id = ps.scenario_id
INNER JOIN @proposals p ON p.proposal_number = pc.proposal_number
ORDER BY pc.proposal_number, ps.scenario_kind, ps.created_at;