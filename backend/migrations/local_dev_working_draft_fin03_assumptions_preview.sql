/*
  local_dev_working_draft_fin03_assumptions_preview.sql
  READ-ONLY inspection — PriceTrack_Dev working drafts vs FIN-03 bench policy (5%).

  Does not UPDATE data. Review output before local_dev_working_draft_fin03_assumptions_apply.sql.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

SELECT
    pc.proposal_number,
    pc.case_id,
    wd.draft_id,
    wd.draft_status,
    wd.vertical,
    wd.bench_loading_pct,
    wd.hours_per_month,
    wd.calculation_revision,
    wd.saved_revision,
    CASE
        WHEN wd.bench_loading_pct IS NULL THEN N'missing_bench'
        WHEN ABS(CAST(wd.bench_loading_pct AS FLOAT) - 0.05) < 0.0001 THEN N'fin03_ok'
        ELSE N'fin03_mismatch'
    END AS bench_policy_check,
    pv.version_id,
    pv.version_number,
    pv.version_status,
    pv.captured_draft_revision,
    CASE
        WHEN pv.version_id IS NULL THEN N'no_version'
        WHEN pv.captured_draft_revision = wd.saved_revision THEN N'same_revision_as_save'
        ELSE N'capture_revision_differs'
    END AS capture_revision_check
FROM pt.pricing_case AS pc
INNER JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
LEFT JOIN pt.pricing_version AS pv
    ON pv.case_id = pc.case_id
   AND pv.source_draft_id = wd.draft_id
   AND pv.version_number = (
        SELECT MAX(version_number)
        FROM pt.pricing_version AS pv2
        WHERE pv2.case_id = pc.case_id AND pv2.source_draft_id = wd.draft_id
    )
ORDER BY pc.proposal_number;