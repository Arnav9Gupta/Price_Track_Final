/*
  local_dev_draft_resource_cost_master_audit_readonly.sql
  READ-ONLY — editable working-draft resource costs vs pt.master_cost_rate (PriceTrack_Dev).
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

IF OBJECT_ID(N'pt.draft_resource', N'U') IS NULL OR OBJECT_ID(N'pt.master_cost_rate', N'U') IS NULL
BEGIN
    SELECT N'Required tables missing' AS blocker;
    RETURN;
END;

SELECT
    wd.draft_id,
    pc.case_number,
    pc.status AS case_status,
    wd.draft_status,
    dr.draft_resource_id,
    dr.delivery_side,
    LTRIM(RTRIM(dr.category_snapshot)) AS category_snapshot,
    LTRIM(RTRIM(dr.role_ref)) AS role_ref,
    REPLACE(LTRIM(RTRIM(dr.experience_snapshot)), NCHAR(8211), N'-') AS experience_snapshot,
    dr.effective_cost_rate,
    m.cost_per_hour AS master_cost_per_hour,
    dr.rate_source_ref,
    CASE
        WHEN m.cost_per_hour IS NULL THEN N'missing_master'
        WHEN dr.effective_cost_rate IS NULL THEN N'no_persisted_cost'
        WHEN dr.effective_cost_rate <> m.cost_per_hour THEN N'differs_from_master'
        ELSE N'aligned'
    END AS reconciliation_status
FROM pt.working_draft wd
JOIN pt.pricing_case pc ON pc.case_id = wd.case_id
JOIN pt.draft_resource dr ON dr.draft_id = wd.draft_id
LEFT JOIN pt.master_cost_rate m
    ON m.delivery_side = dr.delivery_side
   AND LTRIM(RTRIM(m.category_snapshot)) = LTRIM(RTRIM(dr.category_snapshot))
   AND LTRIM(RTRIM(m.role_ref)) = LTRIM(RTRIM(dr.role_ref))
   AND REPLACE(LTRIM(RTRIM(m.experience_snapshot)), NCHAR(8211), N'-') =
       REPLACE(LTRIM(RTRIM(dr.experience_snapshot)), NCHAR(8211), N'-')
WHERE wd.draft_status = N'Editable'
  AND dr.category_snapshot IS NOT NULL
  AND dr.role_ref IS NOT NULL
  AND dr.experience_snapshot IS NOT NULL
  AND (
        m.cost_per_hour IS NULL
        OR dr.effective_cost_rate IS NULL
        OR dr.effective_cost_rate <> m.cost_per_hour
      )
ORDER BY pc.case_number, dr.delivery_side, dr.category_snapshot, dr.role_ref, dr.experience_snapshot;