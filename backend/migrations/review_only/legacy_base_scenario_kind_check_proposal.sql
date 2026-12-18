/*
  review_only — extend pt.pricing_scenario scenario_kind CHECK to allow LegacyBase.
  Run only if local_dev_legacy_scenario_reclassify_preview reports a restrictive CHECK.
  Do not deploy from Cursor; review in SSMS and apply via your normal migration process.
*/
IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59750, N'Example targets PriceTrack_Dev — adjust for environment.', 1;

DECLARE @check_name sysname = (
    SELECT TOP (1) cc.name
    FROM sys.check_constraints AS cc
    WHERE cc.parent_object_id = OBJECT_ID(N'pt.pricing_scenario')
      AND cc.definition LIKE N'%scenario_kind%'
    ORDER BY cc.name
);

IF @check_name IS NULL
BEGIN
    PRINT N'No scenario_kind CHECK found — LegacyBase may already be unconstrained.';
    RETURN;
END

DECLARE @def nvarchar(max) = (
    SELECT definition FROM sys.check_constraints WHERE name = @check_name
);

IF @def LIKE N'%LegacyBase%'
BEGIN
    PRINT N'CHECK already permits LegacyBase.';
    RETURN;
END

PRINT N'Current definition:';
PRINT @def;
PRINT N'-- Manual step: ALTER TABLE pt.pricing_scenario DROP CONSTRAINT ...';
PRINT N'-- Then ADD CONSTRAINT with (scenario_kind IN (N''Base'', N''Saved'', N''LegacyBase'')) or equivalent.';