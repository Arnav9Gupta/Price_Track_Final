/*
  READ-ONLY — Approval submit-preview / submission workflow schema verification.
  Target: PriceTrack_Dev (run in SSMS against the same database FastAPI uses).
*/
SET NOCOUNT ON;

DECLARE @case_id UNIQUEIDENTIFIER = 'e44070b4-c7cd-51a9-be17-f01816d3c9da';

PRINT N'=== Database context ===';
SELECT DB_NAME() AS current_database, @@SERVERNAME AS server_name;

PRINT N'=== Working draft save metadata ===';
SELECT wd.case_id, wd.draft_id, wd.draft_status, wd.saved_revision, wd.saved_at, wd.saved_by
FROM pt.working_draft AS wd
WHERE wd.case_id = @case_id;

PRINT N'=== DraftRevisionSaved durable calculation events ===';
SELECT TOP (20)
    ce.event_type,
    ce.occurred_at,
    JSON_VALUE(
        CASE WHEN ISJSON(ce.details_json) = 1 THEN ce.details_json ELSE N'{}' END,
        '$.saved_revision'
    ) AS event_saved_revision,
    CASE WHEN ISJSON(ce.details_json) = 1 THEN 1 ELSE 0 END AS details_is_json
FROM pt.case_event AS ce
WHERE ce.case_id = @case_id
  AND ce.event_type IN (N'DraftRevisionSaved', N'DraftSaved')
ORDER BY ce.occurred_at DESC;

PRINT N'=== Captured pricing versions (expect none before first successful submit) ===';
SELECT pv.version_id, pv.version_number, pv.version_status, pv.source_draft_id,
       pv.captured_draft_revision, pv.captured_at
FROM pt.pricing_version AS pv
WHERE pv.case_id = @case_id
ORDER BY pv.version_number;

PRINT N'=== Effective governance versions (expect exactly one row: version 9003) ===';
SELECT governance_version_id, version_number, effective_from, effective_to
FROM pt.governance_version
WHERE effective_from <= SYSUTCDATETIME()
  AND (effective_to IS NULL OR effective_to > SYSUTCDATETIME())
  AND version_number <> 9001
ORDER BY version_number DESC, effective_from DESC;

PRINT N'=== Governance band columns (gm inclusivity) ===';
SELECT
    CASE WHEN COL_LENGTH(N'pt.governance_band', N'gm_min_inclusive') IS NOT NULL THEN 1 ELSE 0 END AS has_gm_min_inclusive,
    CASE WHEN COL_LENGTH(N'pt.governance_band', N'gm_max_inclusive') IS NOT NULL THEN 1 ELSE 0 END AS has_gm_max_inclusive;

PRINT N'=== Approval persistence tables ===';
SELECT OBJECT_ID(N'pt.approval_request', N'U') AS approval_request_table,
       OBJECT_ID(N'pt.approval_step', N'U') AS approval_step_table,
       OBJECT_ID(N'pt.approval_decision', N'U') AS approval_decision_table;

PRINT N'=== Submission workflow triggers (names only) ===';
SELECT t.name, t.is_disabled
FROM sys.triggers AS t
WHERE t.parent_id = OBJECT_ID(N'pt.pricing_version')
   OR t.name IN (
       N'TR_approval_request_no_provisional',
       N'TR_version_status_guard',
       N'TR_version_immutable_inputs',
       N'TR_version_provisional_result_guard'
   )
ORDER BY t.name;

PRINT N'=== TR_version_status_guard definition contains PTSUBMIT ===';
SELECT CASE
    WHEN OBJECT_DEFINITION(OBJECT_ID(N'TR_version_status_guard')) LIKE N'%PTSUBMIT%' THEN 1
    ELSE 0
END AS status_guard_has_ptsubmit;

PRINT N'=== Reproduce captured-version lookup (read-only) ===';
SELECT TOP (1) pv.version_id, pv.version_number, pv.version_status, pv.captured_draft_revision
FROM pt.pricing_version AS pv
INNER JOIN pt.working_draft AS wd
    ON wd.case_id = pv.case_id AND wd.draft_id = pv.source_draft_id
WHERE pv.case_id = @case_id
  AND pv.captured_draft_revision = wd.saved_revision
ORDER BY pv.version_number DESC;

PRINT N'=== case_display_id column present ===';
SELECT CASE WHEN COL_LENGTH(N'pt.pricing_case', N'case_display_id') IS NOT NULL THEN 1 ELSE 0 END AS has_case_display_id;