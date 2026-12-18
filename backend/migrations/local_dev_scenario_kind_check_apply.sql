/*
  local_dev_scenario_kind_check_apply.sql
  CONTROLLED APPLY — extend CK_scenario_kind to permit LegacyBase.

  @ConfirmApply = 1 after preview
  @Execute = 1 to COMMIT (default 0 = rollback dry-run)
  Cursor does not execute this script.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59810, N'This script must run on PriceTrack_Dev only.', 1;

IF @@TRANCOUNT > 0
    THROW 59811, N'Abort: an open transaction would interfere with this migration.', 1;

DECLARE @ConfirmApply bit = 0;
DECLARE @Execute bit = 0;
DECLARE @ConstraintName sysname = N'CK_scenario_kind';
DECLARE @ExpectedDefinition nvarchar(max) = N'([scenario_kind]=N''Saved'' OR [scenario_kind]=N''Base'')';

IF @ConfirmApply <> 1
    THROW 59812, N'Set @ConfirmApply = 1 after preview.', 1;

DECLARE @ActualDefinition nvarchar(max) = (
    SELECT cc.definition
    FROM sys.check_constraints AS cc
    WHERE cc.parent_object_id = OBJECT_ID(N'pt.pricing_scenario') AND cc.name = @ConstraintName
);

IF @ActualDefinition IS NULL
    THROW 59813, N'CK_scenario_kind not found.', 1;

IF REPLACE(REPLACE(@ActualDefinition, N' ', N''), CHAR(9), N'') <>
   REPLACE(REPLACE(@ExpectedDefinition, N' ', N''), CHAR(9), N'')
    THROW 59814, N'CK_scenario_kind definition mismatch — run preview.', 1;

IF EXISTS (
    SELECT 1 FROM pt.pricing_scenario AS ps
    WHERE ps.scenario_kind NOT IN (N'Base', N'Saved')
)
    THROW 59815, N'Unexpected scenario_kind values — resolve before migration.', 1;

IF DATALENGTH(N'LegacyBase') / 2 > (
    SELECT c.max_length
    FROM sys.columns AS c
    WHERE c.object_id = OBJECT_ID(N'pt.pricing_scenario') AND c.name = N'scenario_kind'
)
    THROW 59816, N'scenario_kind column too short for LegacyBase.', 1;

DECLARE @IndexFilter nvarchar(max) = (
    SELECT i.filter_definition
    FROM sys.indexes AS i
    WHERE i.object_id = OBJECT_ID(N'pt.pricing_scenario')
      AND i.name = N'UX_pricing_scenario_one_base_per_case'
);

IF @IndexFilter IS NULL
    THROW 59817, N'UX_pricing_scenario_one_base_per_case missing.', 1;

IF REPLACE(REPLACE(@IndexFilter, N' ', N''), CHAR(9), N'') <>
   REPLACE(REPLACE(N'([scenario_kind]=N''Base'' AND [deleted_at] IS NULL)', N' ', N''), CHAR(9), N'')
    THROW 59818, N'Filtered unique index definition unexpected.', 1;

DECLARE @ScenarioRowCount bigint = (SELECT COUNT_BIG(*) FROM pt.pricing_scenario);

BEGIN TRY
    BEGIN TRANSACTION;

    IF (SELECT COUNT_BIG(*) FROM pt.pricing_scenario) <> @ScenarioRowCount
        THROW 59819, N'TXN GUARD FAILED: pricing_scenario row count changed before constraint swap.', 1;

    IF NOT EXISTS (
        SELECT 1 FROM sys.check_constraints AS cc
        WHERE cc.parent_object_id = OBJECT_ID(N'pt.pricing_scenario')
          AND cc.name = @ConstraintName
          AND cc.is_disabled = 0
          AND cc.is_not_trusted = 0
    )
        THROW 59820, N'TXN GUARD FAILED: CK_scenario_kind not enabled/trusted under lock.', 1;

    ALTER TABLE pt.pricing_scenario DROP CONSTRAINT CK_scenario_kind;

    ALTER TABLE pt.pricing_scenario WITH CHECK ADD CONSTRAINT CK_scenario_kind CHECK (
        scenario_kind IN (N'Base', N'Saved', N'LegacyBase')
    );

    IF NOT EXISTS (
        SELECT 1 FROM sys.check_constraints AS cc
        WHERE cc.parent_object_id = OBJECT_ID(N'pt.pricing_scenario')
          AND cc.name = @ConstraintName
          AND cc.is_disabled = 0
          AND cc.is_not_trusted = 0
          AND cc.definition LIKE N'%LegacyBase%'
    )
        THROW 59821, N'Post-migration verification failed: CK_scenario_kind not trusted/enabled with LegacyBase.', 1;

    IF (SELECT COUNT_BIG(*) FROM pt.pricing_scenario) <> @ScenarioRowCount
        THROW 59822, N'Post-migration verification failed: pricing_scenario row count changed.', 1;

    IF NOT EXISTS (
        SELECT 1
        FROM sys.indexes AS i
        WHERE i.object_id = OBJECT_ID(N'pt.pricing_scenario')
          AND i.name = N'UX_pricing_scenario_one_base_per_case'
          AND i.is_unique = 1
          AND i.is_disabled = 0
          AND i.has_filter = 1
    )
        THROW 59823, N'Post-migration verification failed: filtered unique index state.', 1;

    SELECT N'pre_commit_verification' AS section,
           @Execute AS execute_flag,
           (SELECT cc.definition FROM sys.check_constraints AS cc
            WHERE cc.parent_object_id = OBJECT_ID(N'pt.pricing_scenario') AND cc.name = @ConstraintName) AS new_check_definition,
           @ScenarioRowCount AS pricing_scenario_rows;

    IF @Execute = 1
    BEGIN
        COMMIT TRANSACTION;
        PRINT N'CK_scenario_kind migration committed.';
    END
    ELSE
    BEGIN
        ROLLBACK TRANSACTION;
        PRINT N'Dry-run OK — set @Execute = 1 to commit.';
    END
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;