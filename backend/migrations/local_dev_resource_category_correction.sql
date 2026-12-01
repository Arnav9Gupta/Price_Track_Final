/*
  local_dev_resource_category_correction.sql
  READ-ONLY PREVIEW — PriceTrack_Dev only.

  Corrects mistaken AIML assignments on Offshore Working Draft rows after
  local_dev_resource_classification_backfill.sql (empty category_snapshot
  was mapped to AIML before role_ref / delivery_side were considered).

  Evidence (synthetic Live seed convention + frontend liveMappers.selfcheck.ts):
    Onshore  · role_ref / legacy label "Fictional Data Science"     → AIML
    Offshore · role_ref / legacy label "Fictional Data Engineering" → Data Engineering

  This script does NOT perform UPDATEs.
  Run local_dev_resource_category_correction_apply.sql after approving preview.

  Does NOT modify pt.scenario_resource or pt.version_resource.
  Cursor does not execute SQL.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

IF OBJECT_ID(N'pt.draft_resource', N'U') IS NULL
   OR OBJECT_ID(N'pt.working_draft', N'U') IS NULL
   OR OBJECT_ID(N'pt.pricing_case', N'U') IS NULL
BEGIN
    THROW 59820, N'Expected pt.pricing_case, pt.working_draft, pt.draft_resource', 1;
END;

/* ----- Evidence: historical scenario snapshots (read-only, not modified) ----- */
PRINT N'=== Evidence — latest scenario_resource labels per draft row (if any) ===';
IF OBJECT_ID(N'pt.scenario_resource', N'U') IS NOT NULL
BEGIN
    SELECT
        r.draft_resource_id,
        r.delivery_side AS draft_delivery_side,
        r.category_snapshot AS draft_category_current,
        sr.category_snapshot AS scenario_category_snapshot,
        sr.role_ref AS scenario_role_ref
    FROM pt.draft_resource AS r
    OUTER APPLY (
        SELECT TOP (1)
            s.category_snapshot,
            s.role_ref
        FROM pt.scenario_resource AS s
        WHERE s.source_draft_resource_id = r.draft_resource_id
        ORDER BY s.scenario_resource_id DESC
    ) AS sr
    WHERE
        LOWER(LTRIM(RTRIM(ISNULL(sr.role_ref, N'')))) LIKE N'fictional data eng%'
        OR LOWER(LTRIM(RTRIM(ISNULL(sr.role_ref, N'')))) LIKE N'fictional data sci%'
        OR LOWER(LTRIM(RTRIM(ISNULL(sr.category_snapshot, N'')))) LIKE N'fictional%'
    ORDER BY r.delivery_side, r.draft_resource_id;
END;

PRINT N'=== Current distribution (all working drafts) ===';
SELECT
    LOWER(LTRIM(RTRIM(r.delivery_side))) AS delivery_side,
    r.category_snapshot,
    r.role_ref,
    COUNT_BIG(*) AS row_count
FROM pt.draft_resource AS r
INNER JOIN pt.working_draft AS wd ON wd.draft_id = r.draft_id
GROUP BY LOWER(LTRIM(RTRIM(r.delivery_side))), r.category_snapshot, r.role_ref
ORDER BY delivery_side, row_count DESC;

PRINT N'=== PREVIEW — proposed category correction (Offshore AIML → Data Engineering) ===';

;WITH proposed AS (
    SELECT
        pc.case_id,
        pc.proposal_number,
        pc.case_status,
        wd.draft_id,
        wd.draft_status,
        r.draft_resource_id,
        LOWER(LTRIM(RTRIM(r.delivery_side))) AS delivery_side,
        r.category_snapshot AS category_current,
        N'Data Engineering' AS category_proposed,
        r.role_ref,
        r.experience_snapshot,
        r.effective_cost_rate,
        r.effective_price_rate,
        CASE
            WHEN wd.draft_status <> N'Editable' THEN N'excluded — draft not Editable'
            WHEN LOWER(LTRIM(RTRIM(pc.case_status))) LIKE N'%approved%'
                OR LOWER(LTRIM(RTRIM(pc.case_status))) LIKE N'%submit%'
            THEN N'excluded — case Submitted/Approved workflow'
            WHEN LOWER(LTRIM(RTRIM(r.delivery_side))) <> N'offshore' THEN N'preserve — Onshore AIML'
            WHEN LTRIM(RTRIM(ISNULL(r.category_snapshot, N''))) <> N'AIML' THEN N'no change — not AIML'
            ELSE N'eligible — correct to Data Engineering'
        END AS correction_action,
        CASE
            WHEN LOWER(LTRIM(RTRIM(r.delivery_side))) = N'offshore'
                AND LTRIM(RTRIM(ISNULL(r.category_snapshot, N''))) = N'AIML'
            THEN N'Offshore delivery + synthetic Fictional Data Engineering seed convention'
            WHEN LOWER(LTRIM(RTRIM(r.delivery_side))) = N'onshore'
                AND LTRIM(RTRIM(ISNULL(r.category_snapshot, N''))) = N'AIML'
            THEN N'Onshore delivery + Fictional Data Science → AIML (keep)'
            ELSE N'n/a'
        END AS evidence_note
    FROM pt.pricing_case AS pc
    INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
    INNER JOIN pt.draft_resource AS r ON r.draft_id = wd.draft_id
)
SELECT *
FROM proposed
WHERE correction_action LIKE N'eligible%'
   OR correction_action LIKE N'preserve%'
ORDER BY correction_action, case_id, delivery_side, draft_resource_id;

PRINT N'=== PREVIEW summary counts ===';
;WITH proposed AS (
    SELECT
        r.draft_resource_id,
        wd.draft_status,
        pc.case_status,
        LOWER(LTRIM(RTRIM(r.delivery_side))) AS delivery_side,
        LTRIM(RTRIM(ISNULL(r.category_snapshot, N''))) AS category_current,
        CASE
            WHEN wd.draft_status <> N'Editable' THEN 0
            WHEN LOWER(LTRIM(RTRIM(pc.case_status))) LIKE N'%approved%'
                OR LOWER(LTRIM(RTRIM(pc.case_status))) LIKE N'%submit%'
            THEN 0
            WHEN LOWER(LTRIM(RTRIM(r.delivery_side))) = N'offshore'
                AND LTRIM(RTRIM(ISNULL(r.category_snapshot, N''))) = N'AIML'
            THEN 1
            ELSE 0
        END AS eligible_offshore_aiml_fix
    FROM pt.pricing_case AS pc
    INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
    INNER JOIN pt.draft_resource AS r ON r.draft_id = wd.draft_id
)
SELECT
    SUM(eligible_offshore_aiml_fix) AS eligible_rows_to_update,
    COUNT_BIG(*) AS total_draft_resources,
    SUM(CASE WHEN delivery_side = N'offshore' AND category_current = N'AIML' THEN 1 ELSE 0 END) AS offshore_aiml_all_statuses,
    SUM(CASE WHEN delivery_side = N'onshore' AND category_current = N'AIML' THEN 1 ELSE 0 END) AS onshore_aiml_preserved
FROM proposed;

PRINT N'=== Excluded rows (would not be updated by apply script) ===';
;WITH proposed AS (
    SELECT
        pc.proposal_number,
        pc.case_status,
        wd.draft_status,
        r.draft_resource_id,
        r.delivery_side,
        r.category_snapshot,
        CASE
            WHEN wd.draft_status <> N'Editable' THEN N'excluded — draft not Editable'
            WHEN LOWER(LTRIM(RTRIM(pc.case_status))) LIKE N'%approved%'
                OR LOWER(LTRIM(RTRIM(pc.case_status))) LIKE N'%submit%'
            THEN N'excluded — case Submitted/Approved workflow'
            WHEN LOWER(LTRIM(RTRIM(r.delivery_side))) = N'offshore'
                AND LTRIM(RTRIM(ISNULL(r.category_snapshot, N''))) = N'AIML'
            THEN N'eligible'
            ELSE N'not targeted'
        END AS status
    FROM pt.pricing_case AS pc
    INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
    INNER JOIN pt.draft_resource AS r ON r.draft_id = wd.draft_id
)
SELECT *
FROM proposed
WHERE status LIKE N'excluded%'
ORDER BY status, proposal_number, draft_resource_id;

PRINT N'Preview complete. Approve result sets, then run local_dev_resource_category_correction_apply.sql';