/*
  step6g_p3_abandon_unsubmitted_provisional_preview.sql
  READ-ONLY — P3 abandon contract and Opportunity 01 / 02 provisional posture.

  Opportunities under review (New Business workflow):
    PT5A-2026-0001 — New Business, New Customer
    PT5A-2026-0002 — New Business, Existing Customer

  Never treats missing pt.fn_provisional_snapshot_incomplete as abandon-eligible.

  Target: PriceTrack_Dev only.
  Cursor does not execute this script.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

DECLARE @FnIncompleteExists bit = CASE
    WHEN OBJECT_ID(N'pt.fn_provisional_snapshot_incomplete', N'FN') IS NOT NULL THEN 1
    ELSE 0
END;

DECLARE @FnContractExists bit = CASE
    WHEN OBJECT_ID(N'pt.fn_p3_abandon_contract_active', N'FN') IS NOT NULL THEN 1
    ELSE 0
END;

DECLARE @ReviewedProposals TABLE (
    proposal_number nvarchar(64) NOT NULL PRIMARY KEY,
    fixture_label nvarchar(64) NOT NULL
);

INSERT INTO @ReviewedProposals (proposal_number, fixture_label)
VALUES
    (N'PT5A-2026-0001', N'new_business_new_customer'),
    (N'PT5A-2026-0002', N'new_business_existing_customer');

SELECT N'=== CONTRACT (DYNAMIC SQL) ===' AS section;

IF @FnContractExists = 0
    SELECT N'fn_p3_abandon_contract_active' AS object_name, CAST(0 AS bit) AS contract_active;
ELSE
BEGIN
    DECLARE @ContractActive bit;
    EXEC sys.sp_executesql N'SELECT @a = pt.fn_p3_abandon_contract_active()', N'@a bit OUTPUT', @a = @ContractActive OUTPUT;
    SELECT N'fn_p3_abandon_contract_active' AS object_name, @ContractActive AS contract_active;
END;

SELECT
    N'fn_provisional_snapshot_incomplete' AS object_name,
    CASE WHEN @FnIncompleteExists = 1 THEN N'deployed' ELSE N'missing_manual_review_required' END AS status;

SELECT N'fn_pt_abandon_session_authorized' AS object_name,
       CASE WHEN OBJECT_ID(N'pt.fn_pt_abandon_session_authorized', N'FN') IS NULL
            THEN N'missing' ELSE N'deployed' END AS status;

SELECT N'sp_abandon_unsubmitted_provisional_capture' AS object_name,
       CASE WHEN OBJECT_ID(N'pt.sp_abandon_unsubmitted_provisional_capture', N'P') IS NULL
            THEN N'missing' ELSE N'deployed' END AS status;

SELECT N'=== CASE + WORKING DRAFT (FIN-03) ===' AS section;

SELECT
    rp.proposal_number,
    rp.fixture_label,
    pc.case_id,
    pc.case_status,
    wd.draft_id,
    wd.draft_status,
    wd.bench_loading_pct,
    wd.calculation_revision,
    wd.saved_revision,
    CASE
        WHEN wd.bench_loading_pct IS NULL THEN N'missing_bench'
        WHEN ABS(CAST(wd.bench_loading_pct AS FLOAT) - 0.05) < 0.0001
         AND wd.calculation_revision = N'STEP6E-APPROVED-CORE-FIN03' THEN N'fin03_aligned'
        ELSE N'fin03_mismatch'
    END AS fin03_working_draft_check
FROM @ReviewedProposals AS rp
LEFT JOIN pt.pricing_case AS pc ON pc.proposal_number = rp.proposal_number
LEFT JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
ORDER BY rp.proposal_number;

SELECT N'=== PROVISIONAL V1 HEADERS ===' AS section;

SELECT
    rp.proposal_number,
    pc.case_id,
    pv.version_id,
    pv.version_number,
    pv.version_status,
    pv.submitted_at,
    pv.captured_draft_revision,
    wd.saved_revision AS current_saved_revision
FROM @ReviewedProposals AS rp
LEFT JOIN pt.pricing_case AS pc ON pc.proposal_number = rp.proposal_number
LEFT JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
LEFT JOIN pt.pricing_version AS pv
    ON pv.case_id = pc.case_id
   AND pv.version_number = 1
ORDER BY rp.proposal_number;

IF OBJECT_ID(N'tempdb..#P3PreviewIncomplete') IS NOT NULL
    DROP TABLE #P3PreviewIncomplete;

CREATE TABLE #P3PreviewIncomplete (
    version_id uniqueidentifier NOT NULL PRIMARY KEY,
    db_incomplete bit NULL,
    fn_available bit NOT NULL
);

IF @FnIncompleteExists = 1
BEGIN
    INSERT INTO #P3PreviewIncomplete (version_id, db_incomplete, fn_available)
    SELECT
        vpr.version_id,
        pt.fn_provisional_snapshot_incomplete(vpr.preview_json, vpr.blockers_json),
        1
    FROM @ReviewedProposals AS rp
    INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = rp.proposal_number
    INNER JOIN pt.pricing_version AS pv ON pv.case_id = pc.case_id
    INNER JOIN pt.version_provisional_result AS vpr ON vpr.version_id = pv.version_id;
END
ELSE
BEGIN
    INSERT INTO #P3PreviewIncomplete (version_id, db_incomplete, fn_available)
    SELECT vpr.version_id, NULL, 0
    FROM @ReviewedProposals AS rp
    INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = rp.proposal_number
    INNER JOIN pt.pricing_version AS pv ON pv.case_id = pc.case_id
    INNER JOIN pt.version_provisional_result AS vpr ON vpr.version_id = pv.version_id;
END;

SELECT N'=== FINANCIAL COMPLETENESS (VPR) ===' AS section;

SELECT
    rp.proposal_number,
    pv.version_id,
    pv.version_number,
    vpr.financial_status,
    inc.fn_available,
    inc.db_incomplete,
    CASE
        WHEN vpr.preview_json IS NULL THEN N'preview_null'
        WHEN ISJSON(vpr.preview_json) <> 1 THEN N'preview_invalid_json'
        WHEN LOWER(ISNULL(JSON_VALUE(vpr.preview_json, N'$.status'), N'')) = N'blocked' THEN N'preview_status_blocked'
        WHEN inc.fn_available = 0 THEN N'manual_review_fn_missing'
        WHEN inc.db_incomplete = 1 THEN N'incomplete_confirmed'
        WHEN inc.db_incomplete = 0 THEN N'complete_or_fail_closed'
        ELSE N'manual_review_ambiguous'
    END AS financial_completeness_hint,
    LEFT(vpr.preview_json, 200) AS preview_json_prefix
FROM @ReviewedProposals AS rp
INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = rp.proposal_number
LEFT JOIN pt.pricing_version AS pv ON pv.case_id = pc.case_id AND pv.version_number = 1
LEFT JOIN pt.version_provisional_result AS vpr ON vpr.version_id = pv.version_id
LEFT JOIN #P3PreviewIncomplete AS inc ON inc.version_id = vpr.version_id
ORDER BY rp.proposal_number;

SELECT N'=== P3 ABANDON ELIGIBILITY (GUARDED) ===' AS section;

SELECT
    rp.proposal_number,
    pc.case_id,
    pv.version_id,
    pv.version_number,
    pv.version_status,
    pv.submitted_at,
    CASE
        WHEN pv.version_id IS NULL THEN N'no_provisional_version'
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
        WHEN inc.fn_available = 0 THEN N'manual_review_incomplete_fn_missing'
        WHEN inc.db_incomplete = 0 THEN N'snapshot_complete_not_abandonable'
        WHEN inc.db_incomplete = 1 THEN N'p3_abandon_eligible_incomplete'
        ELSE N'manual_review_ambiguous'
    END AS p3_abandon_eligibility,
    inc.db_incomplete AS fn_incomplete_flag
FROM @ReviewedProposals AS rp
LEFT JOIN pt.pricing_case AS pc ON pc.proposal_number = rp.proposal_number
LEFT JOIN pt.pricing_version AS pv ON pv.case_id = pc.case_id AND pv.version_number = 1
LEFT JOIN #P3PreviewIncomplete AS inc ON inc.version_id = pv.version_id
ORDER BY rp.proposal_number;

SELECT N'=== APPROVALS / NOTIFICATIONS / CASE_EVENT ===' AS section;

SELECT
    rp.proposal_number,
    pv.version_id,
    pv.version_number,
    (SELECT COUNT(*) FROM pt.approval_request ar WHERE ar.version_id = pv.version_id) AS approval_request_count,
    (SELECT COUNT(*) FROM pt.approval_step st
     INNER JOIN pt.approval_request ar ON ar.approval_request_id = st.approval_request_id
     WHERE ar.version_id = pv.version_id) AS approval_step_count,
    CASE WHEN OBJECT_ID(N'pt.notification_event', N'U') IS NULL THEN NULL
         ELSE (SELECT COUNT(*) FROM pt.notification_event ne WHERE ne.version_id = pv.version_id)
    END AS notification_event_count,
    CASE WHEN COL_LENGTH(N'pt.case_event', N'version_id') IS NULL THEN NULL
         ELSE (SELECT COUNT(*) FROM pt.case_event ce WHERE ce.version_id = pv.version_id)
    END AS case_event_version_fk_count
FROM @ReviewedProposals AS rp
INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = rp.proposal_number
LEFT JOIN pt.pricing_version AS pv ON pv.case_id = pc.case_id
WHERE pv.version_id IS NOT NULL
ORDER BY rp.proposal_number, pv.version_number;

SELECT N'=== SUPERSEDING VERSIONS ===' AS section;

SELECT
    rp.proposal_number,
    child.version_id AS child_version_id,
    child.version_number AS child_version_number,
    child.version_status AS child_status,
    child.supersedes_version_id
FROM @ReviewedProposals AS rp
INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = rp.proposal_number
INNER JOIN pt.pricing_version AS child ON child.case_id = pc.case_id
WHERE child.supersedes_version_id IS NOT NULL
ORDER BY rp.proposal_number, child.version_number;

SELECT N'=== CHILD ROW COUNTS (PROVISIONAL V1) ===' AS section;

SELECT
    rp.proposal_number,
    pv.version_id,
    (SELECT COUNT(*) FROM pt.version_resource vr WHERE vr.version_id = pv.version_id) AS version_resource_count,
    (SELECT COUNT(*) FROM pt.version_additional_cost vac WHERE vac.version_id = pv.version_id) AS version_additional_cost_count,
    CASE WHEN OBJECT_ID(N'pt.version_cola', N'U') IS NULL THEN NULL
         ELSE (SELECT COUNT(*) FROM pt.version_cola vc WHERE vc.version_id = pv.version_id) END AS version_cola_count,
    (SELECT COUNT(*) FROM pt.version_provisional_result vpr WHERE vpr.version_id = pv.version_id) AS version_provisional_result_count,
    (SELECT COUNT(*) FROM pt.version_financial_result vfr WHERE vfr.version_id = pv.version_id) AS version_financial_result_count
FROM @ReviewedProposals AS rp
INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = rp.proposal_number
INNER JOIN pt.pricing_version AS pv ON pv.case_id = pc.case_id AND pv.version_number = 1
ORDER BY rp.proposal_number;

SELECT N'=== HISTORICAL SUBMITTED / APPROVED ON CASE ===' AS section;

SELECT
    rp.proposal_number,
    pv.version_id,
    pv.version_number,
    pv.version_status,
    pv.submitted_at
FROM @ReviewedProposals AS rp
INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = rp.proposal_number
INNER JOIN pt.pricing_version AS pv ON pv.case_id = pc.case_id
WHERE pv.version_status IN (N'Submitted', N'Approved', N'Returned')
ORDER BY rp.proposal_number, pv.version_number;