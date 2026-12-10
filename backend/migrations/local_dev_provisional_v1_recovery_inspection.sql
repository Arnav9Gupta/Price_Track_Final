/*
  local_dev_provisional_v1_recovery_inspection.sql
  READ-ONLY — Provisional V1 recovery posture for six reviewed opportunities.

  Opportunities with physical Provisional V1 rows (per manual review):
    PT5A-2026-0001, 0002, 0004, 0005, 0007, 0008

  Also summarizes 0003 and 0009 (no captured pricing versions) for the same FIN-03 bulk scope.

  Does not UPDATE or DELETE. Cursor does not execute this script.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

DECLARE @ScopeProposals TABLE (
    proposal_number nvarchar(64) NOT NULL PRIMARY KEY,
    note nvarchar(128) NULL
);

INSERT INTO @ScopeProposals (proposal_number, note)
VALUES
    (N'PT5A-2026-0001', N'provisional_v1_expected'),
    (N'PT5A-2026-0002', N'provisional_v1_expected'),
    (N'PT5A-2026-0003', N'no_version_expected'),
    (N'PT5A-2026-0004', N'provisional_v1_expected'),
    (N'PT5A-2026-0005', N'provisional_v1_expected'),
    (N'PT5A-2026-0007', N'provisional_v1_expected'),
    (N'PT5A-2026-0008', N'provisional_v1_expected'),
    (N'PT5A-2026-0009', N'no_version_expected');

SELECT N'=== P3 ABANDON CONTRACT (SERVER) ===' AS section;

SELECT
    CASE WHEN OBJECT_ID(N'pt.fn_p3_abandon_contract_active', N'FN') IS NULL
         THEN CAST(0 AS bit)
         ELSE pt.fn_p3_abandon_contract_active() END AS contract_active,
    CASE WHEN OBJECT_ID(N'pt.sp_abandon_unsubmitted_provisional_capture', N'P') IS NULL
         THEN N'missing' ELSE N'deployed' END AS abandon_sp_status;

SELECT N'=== CASE + WORKING DRAFT (FIN-03 / SAVE METADATA) ===' AS section;

SELECT
    sp.proposal_number,
    sp.note AS scope_note,
    pc.case_id,
    pc.case_status,
    wd.draft_id,
    wd.draft_status,
    wd.bench_loading_pct,
    wd.calculation_revision,
    wd.saved_at,
    wd.saved_by,
    wd.saved_revision,
    CASE
        WHEN wd.bench_loading_pct IS NULL THEN N'missing_bench'
        WHEN ABS(CAST(wd.bench_loading_pct AS FLOAT) - 0.05) < 0.0001
         AND wd.calculation_revision = N'STEP6E-APPROVED-CORE-FIN03' THEN N'fin03_aligned'
        ELSE N'fin03_mismatch'
    END AS fin03_working_draft_check
FROM @ScopeProposals AS sp
LEFT JOIN pt.pricing_case AS pc ON pc.proposal_number = sp.proposal_number
LEFT JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
ORDER BY sp.proposal_number;

SELECT N'=== PROVISIONAL V1 (AND ALL VERSIONS) — HEADER ===' AS section;

SELECT
    sp.proposal_number,
    pc.case_id,
    wd.draft_id,
    pv.version_id,
    pv.version_number,
    pv.version_status,
    pv.submitted_at,
    pv.submitted_by,
    pv.captured_draft_revision,
    wd.saved_revision AS current_saved_revision,
    CASE
        WHEN pv.version_id IS NULL THEN N'no_version_row'
        WHEN pv.version_number = 1 AND pv.version_status = N'Provisional' THEN N'provisional_v1_row'
        WHEN pv.version_number = 1 THEN N'v1_non_provisional'
        ELSE N'later_version'
    END AS v1_classification,
    CASE
        WHEN pv.captured_draft_revision IS NULL OR wd.saved_revision IS NULL THEN N'unknown'
        WHEN pv.captured_draft_revision = wd.saved_revision THEN N'same_as_saved'
        ELSE N'differs_from_saved'
    END AS capture_vs_saved_revision
FROM @ScopeProposals AS sp
LEFT JOIN pt.pricing_case AS pc ON pc.proposal_number = sp.proposal_number
LEFT JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
LEFT JOIN pt.pricing_version AS pv ON pv.case_id = pc.case_id
ORDER BY sp.proposal_number, pv.version_number;

SELECT N'=== VERSION_PROVISIONAL_RESULT (FINANCIAL COMPLETENESS) ===' AS section;

SELECT
    pc.proposal_number,
    pv.version_id,
    pv.version_number,
    pv.version_status,
    vpr.financial_status,
    vpr.blockers_json,
    CASE
        WHEN vpr.preview_json IS NULL THEN N'preview_null'
        WHEN ISJSON(vpr.preview_json) <> 1 THEN N'preview_invalid_json'
        WHEN LOWER(ISNULL(JSON_VALUE(vpr.preview_json, N'$.status'), N'')) = N'blocked' THEN N'preview_status_blocked'
        WHEN LOWER(ISNULL(JSON_VALUE(vpr.preview_json, N'$.preview_available'), N'')) = N'false' THEN N'preview_unavailable'
        WHEN JSON_VALUE(vpr.preview_json, N'$.provisional_total_revenue') IS NOT NULL
         AND JSON_VALUE(vpr.preview_json, N'$.provisional_total_cost') IS NOT NULL
            THEN N'preview_has_revenue_and_cost'
        ELSE N'preview_incomplete_or_ambiguous'
    END AS preview_json_completeness_hint,
    LEFT(vpr.preview_json, 256) AS preview_json_prefix,
    CASE
        WHEN OBJECT_ID(N'pt.fn_provisional_snapshot_incomplete', N'FN') IS NULL THEN N'fn_missing'
        WHEN vpr.version_id IS NULL THEN N'no_vpr_row'
        WHEN pt.fn_provisional_snapshot_incomplete(vpr.preview_json, vpr.blockers_json) = 1
            THEN N'incomplete_confirmed'
        ELSE N'complete_or_fail_closed'
    END AS db_incomplete_fn_result
FROM @ScopeProposals AS sp
INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = sp.proposal_number
LEFT JOIN pt.pricing_version AS pv ON pv.case_id = pc.case_id
LEFT JOIN pt.version_provisional_result AS vpr ON vpr.version_id = pv.version_id
WHERE pv.version_number = 1 OR pv.version_id IS NULL
ORDER BY pc.proposal_number, pv.version_number;

SELECT N'=== APPROVAL REQUESTS / STEPS ===' AS section;

SELECT
    pc.proposal_number,
    pv.version_id,
    pv.version_number,
    ar.approval_request_id,
    ar.request_status,
    ar.created_at AS approval_created_at,
    (SELECT COUNT(*) FROM pt.approval_step AS st WHERE st.approval_request_id = ar.approval_request_id) AS approval_step_count
FROM @ScopeProposals AS sp
INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = sp.proposal_number
LEFT JOIN pt.pricing_version AS pv ON pv.case_id = pc.case_id
LEFT JOIN pt.approval_request AS ar ON ar.version_id = pv.version_id
ORDER BY pc.proposal_number, pv.version_number, ar.approval_request_id;

SELECT N'=== NOTIFICATIONS (VERSION-SCOPED) ===' AS section;

SELECT
    pc.proposal_number,
    pv.version_id,
    pv.version_number,
    CASE WHEN OBJECT_ID(N'pt.notification_event', N'U') IS NULL
         THEN N'table_absent'
         ELSE CAST((SELECT COUNT(*) FROM pt.notification_event AS ne WHERE ne.version_id = pv.version_id) AS nvarchar(16))
    END AS notification_event_count
FROM @ScopeProposals AS sp
INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = sp.proposal_number
LEFT JOIN pt.pricing_version AS pv ON pv.case_id = pc.case_id
WHERE pv.version_id IS NOT NULL
ORDER BY pc.proposal_number, pv.version_number;

SELECT N'=== CASE_EVENT VERSION FK / REFERENCES ===' AS section;

SELECT
    pc.proposal_number,
    pv.version_id,
    pv.version_number,
    CASE WHEN COL_LENGTH(N'pt.case_event', N'version_id') IS NULL
         THEN N'column_absent'
         ELSE CAST((SELECT COUNT(*) FROM pt.case_event AS ce WHERE ce.version_id = pv.version_id) AS nvarchar(16))
    END AS case_event_version_fk_count,
    (SELECT COUNT(*)
     FROM pt.case_event AS ce
     WHERE ce.case_id = pc.case_id
       AND ce.details_json LIKE N'%' + CAST(pv.version_id AS nvarchar(36)) + N'%'
    ) AS case_event_details_json_version_mention_count
FROM @ScopeProposals AS sp
INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = sp.proposal_number
LEFT JOIN pt.pricing_version AS pv ON pv.case_id = pc.case_id
WHERE pv.version_id IS NOT NULL
ORDER BY pc.proposal_number, pv.version_number;

SELECT N'=== SUPERSEDING VERSIONS ===' AS section;

SELECT
    pc.proposal_number,
    child.version_id AS child_version_id,
    child.version_number AS child_version_number,
    child.version_status AS child_status,
    child.supersedes_version_id,
    parent.version_number AS supersedes_version_number,
    parent.version_status AS supersedes_version_status
FROM @ScopeProposals AS sp
INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = sp.proposal_number
INNER JOIN pt.pricing_version AS child ON child.case_id = pc.case_id
LEFT JOIN pt.pricing_version AS parent ON parent.version_id = child.supersedes_version_id
WHERE child.supersedes_version_id IS NOT NULL
ORDER BY pc.proposal_number, child.version_number;

SELECT N'=== P3 ABANDON ELIGIBILITY (PER VERSION) ===' AS section;

SELECT
    pc.proposal_number,
    pv.version_id,
    pv.version_number,
    pv.version_status,
    pv.submitted_at,
    vpr.financial_status,
    CASE
        WHEN pv.version_status <> N'Provisional' THEN N'not_provisional'
        WHEN pv.submitted_at IS NOT NULL THEN N'submitted'
        WHEN EXISTS (SELECT 1 FROM pt.approval_request ar WHERE ar.version_id = pv.version_id) THEN N'has_approval_request'
        WHEN EXISTS (SELECT 1 FROM pt.version_financial_result fr WHERE fr.version_id = pv.version_id) THEN N'has_financial_result'
        WHEN EXISTS (
            SELECT 1 FROM pt.pricing_version AS pv2
            WHERE pv2.supersedes_version_id = pv.version_id
        ) THEN N'superseded_by_later_version'
        WHEN COL_LENGTH(N'pt.case_event', N'version_id') IS NOT NULL
         AND EXISTS (SELECT 1 FROM pt.case_event ce WHERE ce.version_id = pv.version_id)
            THEN N'case_event_version_fk'
        WHEN OBJECT_ID(N'pt.notification_event', N'U') IS NOT NULL
         AND EXISTS (SELECT 1 FROM pt.notification_event ne WHERE ne.version_id = pv.version_id)
            THEN N'notification_dependency'
        WHEN OBJECT_ID(N'pt.fn_provisional_snapshot_incomplete', N'FN') IS NOT NULL
         AND pt.fn_provisional_snapshot_incomplete(vpr.preview_json, vpr.blockers_json) = 0
            THEN N'snapshot_complete_not_abandonable'
        WHEN OBJECT_ID(N'pt.fn_provisional_snapshot_incomplete', N'FN') IS NOT NULL
         AND pt.fn_provisional_snapshot_incomplete(vpr.preview_json, vpr.blockers_json) = 1
            THEN N'p3_abandon_eligible_incomplete'
        WHEN vpr.financial_status = N'Blocked' OR vpr.blockers_json IS NOT NULL
            THEN N'likely_incomplete_review_fn'
        ELSE N'review_manually'
    END AS guarded_recovery_eligibility,
    CASE
        WHEN wd.saved_revision IS NOT NULL
         AND pv.captured_draft_revision IS NOT NULL
         AND wd.saved_revision = pv.captured_draft_revision
         AND (
             OBJECT_ID(N'pt.fn_provisional_snapshot_incomplete', N'FN') IS NULL
             OR pt.fn_provisional_snapshot_incomplete(vpr.preview_json, vpr.blockers_json) = 1
         )
            THEN N'app_recovery_save_draft_after_fin03_or_abandon_if_p3'
        WHEN wd.saved_revision IS NOT NULL
         AND pv.captured_draft_revision IS NOT NULL
         AND wd.saved_revision <> pv.captured_draft_revision
            THEN N'resubmit_new_revision_after_save_draft'
        ELSE N'see_fin03_and_save_draft_path'
    END AS application_recovery_hint
FROM @ScopeProposals AS sp
INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = sp.proposal_number
LEFT JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
LEFT JOIN pt.pricing_version AS pv ON pv.case_id = pc.case_id
LEFT JOIN pt.version_provisional_result AS vpr ON vpr.version_id = pv.version_id
WHERE pv.version_number = 1
ORDER BY pc.proposal_number;

SELECT N'=== CHILD ROW COUNTS (PROVISIONAL V1 ONLY) ===' AS section;

SELECT
    pc.proposal_number,
    pv.version_id,
    (SELECT COUNT(*) FROM pt.version_resource vr WHERE vr.version_id = pv.version_id) AS version_resource_count,
    (SELECT COUNT(*) FROM pt.version_additional_cost vac WHERE vac.version_id = pv.version_id) AS version_additional_cost_count,
    CASE WHEN OBJECT_ID(N'pt.version_cola', N'U') IS NULL THEN NULL
         ELSE (SELECT COUNT(*) FROM pt.version_cola vc WHERE vc.version_id = pv.version_id) END AS version_cola_count,
    (SELECT COUNT(*) FROM pt.version_provisional_result vpr WHERE vpr.version_id = pv.version_id) AS version_provisional_result_count,
    (SELECT COUNT(*) FROM pt.version_financial_result vfr WHERE vfr.version_id = pv.version_id) AS version_financial_result_count
FROM @ScopeProposals AS sp
INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = sp.proposal_number
INNER JOIN pt.pricing_version AS pv ON pv.case_id = pc.case_id
WHERE pv.version_number = 1 AND pv.version_status = N'Provisional'
ORDER BY pc.proposal_number;