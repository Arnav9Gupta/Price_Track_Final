/*
  READ-ONLY — scenario_result financial context snapshot columns (PriceTrack_Dev).
*/
SET NOCOUNT ON;
IF DB_NAME() <> N'PriceTrack_Dev' RETURN;

SELECT CASE WHEN OBJECT_ID(N'pt.scenario_result', N'U') IS NULL THEN 0 ELSE 1 END AS table_exists;

DECLARE @cols TABLE (name sysname);
INSERT INTO @cols (name)
SELECT c.name
FROM sys.columns c
WHERE c.object_id = OBJECT_ID(N'pt.scenario_result')
  AND c.name IN (
    N'is_renewal_snapshot',
    N'cola_fraction_snapshot',
    N'project_vertical_snapshot',
    N'onshore_gm_ratio_snapshot',
    N'offshore_gm_ratio_snapshot',
    N'overall_gm_ratio_snapshot'
  );

SELECT c.name AS expected_column, CASE WHEN x.name IS NOT NULL THEN N'present' ELSE N'missing' END AS status
FROM (VALUES
    (N'is_renewal_snapshot'),
    (N'cola_fraction_snapshot'),
    (N'project_vertical_snapshot'),
    (N'onshore_gm_ratio_snapshot'),
    (N'offshore_gm_ratio_snapshot'),
    (N'overall_gm_ratio_snapshot')
) AS c(name)
LEFT JOIN @cols AS x ON x.name = c.name
ORDER BY c.name;

SELECT CASE WHEN (SELECT COUNT(*) FROM @cols) = 6 THEN N'ready' ELSE N'apply_required' END AS migration_status;