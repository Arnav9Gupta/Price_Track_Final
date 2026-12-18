/*
  PREVIEW — reclassify incomplete legacy Base rows to LegacyBase (frees UX_pricing_scenario one-Base index).
  Does NOT fabricate financial totals or revision metadata.
  Operator: review output; run APPLY only after confirmation.
*/
SET NOCOUNT ON;
IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    RAISERROR(N'Run only on PriceTrack_Dev', 16, 1);
    RETURN;
END;

DECLARE @targets TABLE (
    scenario_id UNIQUEIDENTIFIER NOT NULL PRIMARY KEY,
    proposal_number NVARCHAR(64) NOT NULL,
    scenario_name NVARCHAR(256) NOT NULL,
    reason NVARCHAR(256) NOT NULL
);

INSERT INTO @targets (scenario_id, proposal_number, scenario_name, reason)
SELECT ps.scenario_id, pc.proposal_number, ps.scenario_name,
       N'NULL snapshot_contract_version and/or captured_draft_revision — incomplete legacy contract'
FROM pt.pricing_scenario ps
INNER JOIN pt.pricing_case pc ON pc.case_id = ps.case_id
WHERE ps.scenario_kind = N'Base'
  AND ps.deleted_at IS NULL
  AND (
        ps.snapshot_contract_version IS NULL
        OR ps.captured_draft_revision IS NULL
      );

SELECT * FROM @targets ORDER BY proposal_number, scenario_name;

SELECT COUNT(*) AS rows_that_would_reclassify FROM @targets;