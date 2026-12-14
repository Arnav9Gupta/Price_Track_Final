/*
  local_dev_demo_project_vertical_mapping_apply.sql
  Controlled UPDATE of pt.working_draft.vertical for reviewed demo mappings only.

  Prerequisites:
    1. local_dev_opportunity_project_vertical_inspection.sql
    2. Fill #mapping below with proposal_number + proposed_project_vertical
    3. Each proposed value MUST exist in pt.vertical_gm_ratio
    4. Set @CONFIRM_APPLY = 1
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;
DECLARE @CONFIRM_APPLY bit = 0;
IF DB_NAME() <> N'PriceTrack_Dev' THROW 60200, N'PriceTrack_Dev only.', 1;
IF @CONFIRM_APPLY = 0 BEGIN SELECT N'Skipped' AS transaction_status; RETURN; END;

IF OBJECT_ID(N'tempdb..#mapping') IS NOT NULL DROP TABLE #mapping;
CREATE TABLE #mapping (
    proposal_number nvarchar(64) NOT NULL PRIMARY KEY,
    proposed_project_vertical nvarchar(128) NOT NULL
);

/* Operator: INSERT approved rows only, e.g.
INSERT INTO #mapping (proposal_number, proposed_project_vertical) VALUES
    (N'PT5A-2026-0001', N'TMT');
*/

IF NOT EXISTS (SELECT 1 FROM #mapping)
    THROW 60201, N'#mapping is empty — add reviewed rows before apply.', 1;

IF EXISTS (
    SELECT 1 FROM #mapping AS m
    LEFT JOIN pt.vertical_gm_ratio AS v ON v.project_vertical = m.proposed_project_vertical
    WHERE v.project_vertical IS NULL
)
    THROW 60202, N'Proposed vertical not in Vertical GM Master — seed ratios first.', 1;

BEGIN TRY
    BEGIN TRANSACTION;
    UPDATE wd
    SET vertical = m.proposed_project_vertical,
        updated_at = SYSUTCDATETIME()
    FROM pt.working_draft AS wd
    INNER JOIN pt.pricing_case AS pc ON pc.case_id = wd.case_id
    INNER JOIN #mapping AS m ON m.proposal_number = pc.proposal_number;
    SELECT @@ROWCOUNT AS rows_updated, N'Committed — re-Save Draft on each case to refresh saved GM' AS note;
    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;