/*
  READ-ONLY — PriceTrack_Dev scenario staging Save Scenario inspection.
  Run in SSMS after a failed POST /pricing-cases/{case_id}/scenarios.
  Cursor does not execute this script.

  Replace @CaseId with the failing pricing case UUID (e.g. PT5A-2026-0002).
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

DECLARE @CaseId uniqueidentifier = 'd6664878-5e84-55b0-9ae3-a640a887a41d';
DECLARE @Proposal nvarchar(64) = N'PT5A-2026-0002';

SELECT @CaseId = pc.case_id
FROM pt.pricing_case AS pc
WHERE pc.case_id = @CaseId
   OR pc.proposal_number = @Proposal;

PRINT N'=== Tables ===';
SELECT t.name AS table_name
FROM sys.tables AS t
JOIN sys.schemas AS s ON s.schema_id = t.schema_id
WHERE s.name = N'pt'
  AND t.name IN (
    N'pricing_scenario',
    N'scenario_resource',
    N'scenario_additional_cost',
    N'scenario_result',
    N'working_draft',
    N'case_event'
  )
ORDER BY t.name;

PRINT N'=== pricing_scenario columns ===';
SELECT c.name, ty.name AS type_name, c.max_length, c.precision, c.scale, c.is_nullable
FROM sys.columns AS c
JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
WHERE c.object_id = OBJECT_ID(N'pt.pricing_scenario')
ORDER BY c.column_id;

PRINT N'=== scenario_resource columns ===';
SELECT c.name, ty.name AS type_name, c.max_length, c.precision, c.scale, c.is_nullable
FROM sys.columns AS c
JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
WHERE c.object_id = OBJECT_ID(N'pt.scenario_resource')
ORDER BY c.column_id;

PRINT N'=== scenario_result columns (financial snapshot + totals) ===';
SELECT c.name, ty.name AS type_name, c.max_length, c.precision, c.scale, c.is_nullable
FROM sys.columns AS c
JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
WHERE c.object_id = OBJECT_ID(N'pt.scenario_result')
ORDER BY c.column_id;

PRINT N'=== CK_scenario_kind definition ===';
SELECT cc.definition
FROM sys.check_constraints AS cc
WHERE cc.parent_object_id = OBJECT_ID(N'pt.pricing_scenario') AND cc.name = N'CK_scenario_kind';

PRINT N'=== Working draft for case ===';
SELECT wd.*
FROM pt.working_draft AS wd
WHERE wd.case_id = @CaseId;

PRINT N'=== Existing scenarios (non-deleted) ===';
SELECT ps.scenario_id, ps.scenario_name, ps.scenario_kind, ps.snapshot_contract_version,
       ps.captured_draft_revision, ps.created_at
FROM pt.pricing_scenario AS ps
WHERE ps.case_id = @CaseId AND ps.deleted_at IS NULL
ORDER BY ps.created_at, ps.scenario_id;

PRINT N'=== Draft resources (staging lineage sources) ===';
SELECT r.draft_resource_id, r.delivery_side, r.category_snapshot, r.role_ref, r.experience_snapshot,
       r.people, r.months, r.billability_pct, r.unused_capacity_covered,
       r.original_cost_rate, r.original_price_rate, r.rate_source_ref,
       r.effective_cost_rate, r.effective_price_rate, r.rate_currency, r.notes
FROM pt.working_draft AS wd
JOIN pt.draft_resource AS r ON r.draft_id = wd.draft_id
WHERE wd.case_id = @CaseId
ORDER BY r.delivery_side, r.draft_resource_id;

PRINT N'=== Allowed additional cost types ===';
SELECT cost_type_id, cost_code, active
FROM pt.additional_cost_type
WHERE cost_code IN (N'PT5B_1', N'PT5B_2', N'PT5B_3', N'PT5B_4')
ORDER BY cost_code;