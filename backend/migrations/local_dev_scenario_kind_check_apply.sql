/*
  local_dev_scenario_kind_check_apply.sql
  CONTROLLED APPLY — extend CK_scenario_kind to permit LegacyBase.

  Maintenance window: no concurrent DDL on pt.pricing_scenario; apply holds a short
  transaction with schema-modification lock during ALTER TABLE.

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
DECLARE @IndexName sysname = N'UX_pricing_scenario_one_base_per_case';
DECLARE @LegacyBaseLiteral nvarchar(16) = N'LegacyBase';
DECLARE @LegacyBaseBytes int = DATALENGTH(@LegacyBaseLiteral);
DECLARE @ExpectedDefinition nvarchar(max) = N'([scenario_kind]=N''Saved'' OR [scenario_kind]=N''Base'')';
DECLARE @ExpectedIndexFilter nvarchar(max) = N'([scenario_kind]=N''Base'' AND [deleted_at] IS NULL)';
DECLARE @ExpectedIndexKeys nvarchar(256) = N'case_id';

IF @ConfirmApply <> 1
    THROW 59812, N'Set @ConfirmApply = 1 after preview.', 1;

DECLARE @KindTypeName sysname;
DECLARE @KindMaxLength int;

SELECT
    @KindTypeName = ty.name,
    @KindMaxLength = c.max_length
FROM sys.columns AS c
INNER JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
WHERE c.object_id = OBJECT_ID(N'pt.pricing_scenario') AND c.name = N'scenario_kind';

IF @KindTypeName NOT IN (N'nvarchar', N'nchar')
    THROW 59816, N'scenario_kind type must be nvarchar/nchar.', 1;

IF @KindMaxLength <> -1 AND @KindMaxLength < @LegacyBaseBytes
    THROW 59816, N'scenario_kind byte capacity insufficient for LegacyBase.', 1;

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

IF EXISTS (
    SELECT 1
    FROM sys.triggers AS tr
    WHERE tr.parent_id = OBJECT_ID(N'pt.pricing_scenario')
      AND tr.is_ms_shipped = 0
      AND tr.is_disabled = 0
)
    THROW 59815, N'Unexpected enabled triggers on pt.pricing_scenario.', 1;

DECLARE @IndexFilterPre nvarchar(max) = (
    SELECT i.filter_definition
    FROM sys.indexes AS i
    WHERE i.object_id = OBJECT_ID(N'pt.pricing_scenario') AND i.name = @IndexName
);

IF @IndexFilterPre IS NULL
    THROW 59817, N'UX_pricing_scenario_one_base_per_case missing.', 1;

IF REPLACE(REPLACE(@IndexFilterPre, N' ', N''), CHAR(9), N'') <>
   REPLACE(REPLACE(@ExpectedIndexFilter, N' ', N''), CHAR(9), N'')
    THROW 59818, N'Filtered unique index filter_definition unexpected.', 1;

DECLARE @IndexKeysPre nvarchar(256) = (
    SELECT STRING_AGG(c.name, N',') WITHIN GROUP (ORDER BY ic.key_ordinal)
    FROM sys.indexes AS i
    INNER JOIN sys.index_columns AS ic
        ON ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.is_included_column = 0
    INNER JOIN sys.columns AS c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
    WHERE i.object_id = OBJECT_ID(N'pt.pricing_scenario') AND i.name = @IndexName
);

IF ISNULL(@IndexKeysPre, N'') <> @ExpectedIndexKeys
    THROW 59818, N'Filtered unique index key columns unexpected before migration.', 1;

DECLARE @IndexIncludesPre nvarchar(max) = (
    SELECT STRING_AGG(c.name, N',') WITHIN GROUP (ORDER BY ic.index_column_id)
    FROM sys.indexes AS i
    INNER JOIN sys.index_columns AS ic
        ON ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.is_included_column = 1
    INNER JOIN sys.columns AS c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
    WHERE i.object_id = OBJECT_ID(N'pt.pricing_scenario') AND i.name = @IndexName
);

DECLARE @ScenarioRowCount bigint = (SELECT COUNT_BIG(*) FROM pt.pricing_scenario);

BEGIN TRY
    BEGIN TRANSACTION;

    IF (SELECT COUNT_BIG(*) FROM pt.pricing_scenario WITH (HOLDLOCK)) <> @ScenarioRowCount
        THROW 59819, N'TXN GUARD FAILED: pricing_scenario row count changed.', 1;

    DECLARE @TxnCheckDefinition nvarchar(max) = (
        SELECT cc.definition
        FROM sys.check_constraints AS cc WITH (HOLDLOCK)
        WHERE cc.parent_object_id = OBJECT_ID(N'pt.pricing_scenario') AND cc.name = @ConstraintName
    );

    IF @TxnCheckDefinition IS NULL
        THROW 59820, N'TXN GUARD FAILED: CK_scenario_kind missing under transaction.', 1;

    IF REPLACE(REPLACE(@TxnCheckDefinition, N' ', N''), CHAR(9), N'') <>
       REPLACE(REPLACE(@ExpectedDefinition, N' ', N''), CHAR(9), N'')
        THROW 59820, N'TXN GUARD FAILED: CK_scenario_kind definition changed before replace.', 1;

    IF NOT EXISTS (
        SELECT 1 FROM sys.check_constraints AS cc
        WHERE cc.parent_object_id = OBJECT_ID(N'pt.pricing_scenario')
          AND cc.name = @ConstraintName
          AND cc.is_disabled = 0
          AND cc.is_not_trusted = 0
    )
        THROW 59820, N'TXN GUARD FAILED: CK_scenario_kind not enabled/trusted.', 1;

    IF EXISTS (
        SELECT 1
        FROM sys.triggers AS tr
        WHERE tr.parent_id = OBJECT_ID(N'pt.pricing_scenario')
          AND tr.is_ms_shipped = 0
          AND tr.is_disabled = 0
    )
        THROW 59820, N'TXN GUARD FAILED: enabled triggers appeared during transaction.', 1;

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
        THROW 59821, N'Post-migration failed: CK_scenario_kind not trusted/enabled with LegacyBase.', 1;

    IF (SELECT COUNT_BIG(*) FROM pt.pricing_scenario) <> @ScenarioRowCount
        THROW 59822, N'Post-migration failed: pricing_scenario row count changed.', 1;

    DECLARE @IndexFilterPost nvarchar(max) = (
        SELECT i.filter_definition
        FROM sys.indexes AS i
        WHERE i.object_id = OBJECT_ID(N'pt.pricing_scenario') AND i.name = @IndexName
    );

    IF REPLACE(REPLACE(ISNULL(@IndexFilterPost, N''), N' ', N''), CHAR(9), N'') <>
       REPLACE(REPLACE(@ExpectedIndexFilter, N' ', N''), CHAR(9), N'')
        THROW 59823, N'Post-migration failed: index filter_definition changed.', 1;

    DECLARE @IndexKeysPost nvarchar(256) = (
        SELECT STRING_AGG(c.name, N',') WITHIN GROUP (ORDER BY ic.key_ordinal)
        FROM sys.indexes AS i
        INNER JOIN sys.index_columns AS ic
            ON ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.is_included_column = 0
        INNER JOIN sys.columns AS c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
        WHERE i.object_id = OBJECT_ID(N'pt.pricing_scenario') AND i.name = @IndexName
    );

    IF ISNULL(@IndexKeysPost, N'') <> @ExpectedIndexKeys
        THROW 59823, N'Post-migration failed: index key columns changed.', 1;

    DECLARE @IndexIncludesPost nvarchar(max) = (
        SELECT STRING_AGG(c.name, N',') WITHIN GROUP (ORDER BY ic.index_column_id)
        FROM sys.indexes AS i
        INNER JOIN sys.index_columns AS ic
            ON ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.is_included_column = 1
        INNER JOIN sys.columns AS c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
        WHERE i.object_id = OBJECT_ID(N'pt.pricing_scenario') AND i.name = @IndexName
    );

    IF ISNULL(@IndexIncludesPost, N'') <> ISNULL(@IndexIncludesPre, N'')
        THROW 59823, N'Post-migration failed: index included columns changed.', 1;

    IF NOT EXISTS (
        SELECT 1
        FROM sys.indexes AS i
        WHERE i.object_id = OBJECT_ID(N'pt.pricing_scenario')
          AND i.name = @IndexName
          AND i.is_unique = 1
          AND i.is_disabled = 0
          AND i.has_filter = 1
    )
        THROW 59823, N'Post-migration failed: filtered unique index enabled/unique state.', 1;

    SELECT N'pre_commit_verification' AS section,
           @Execute AS execute_flag,
           (SELECT cc.definition FROM sys.check_constraints AS cc
            WHERE cc.parent_object_id = OBJECT_ID(N'pt.pricing_scenario') AND cc.name = @ConstraintName) AS new_check_definition,
           @ScenarioRowCount AS pricing_scenario_rows,
           @IndexKeysPost AS index_key_columns,
           @IndexFilterPost AS index_filter_definition,
           @IndexIncludesPost AS index_included_columns;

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