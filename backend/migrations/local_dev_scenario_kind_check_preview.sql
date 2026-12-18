/*
  local_dev_scenario_kind_check_preview.sql
  READ-ONLY — extend CK_scenario_kind on pt.pricing_scenario to permit LegacyBase.

  Maintenance: run during a quiet window; apply uses a short schema-modification
  transaction on pt.pricing_scenario (no concurrent DDL on this table).
  Cursor does not execute this script.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59800, N'This script must run on PriceTrack_Dev only.', 1;

DECLARE @TableName sysname = N'pt.pricing_scenario';
DECLARE @ConstraintName sysname = N'CK_scenario_kind';
DECLARE @IndexName sysname = N'UX_pricing_scenario_one_base_per_case';
DECLARE @LegacyBaseLiteral nvarchar(16) = N'LegacyBase';
DECLARE @LegacyBaseBytes int = DATALENGTH(@LegacyBaseLiteral);
DECLARE @ExpectedDefinition nvarchar(max) = N'([scenario_kind]=N''Saved'' OR [scenario_kind]=N''Base'')';
DECLARE @ExpectedIndexFilter nvarchar(max) = N'([scenario_kind]=N''Base'' AND [deleted_at] IS NULL)';
DECLARE @NewDefinitionSummary nvarchar(max) = N'CHECK (scenario_kind IN (N''Base'', N''Saved'', N''LegacyBase''))';
DECLARE @ExpectedBaseCount int = 3;
DECLARE @ExpectedSavedCount int = 5;

IF OBJECT_ID(@TableName, N'U') IS NULL
    THROW 59801, N'pt.pricing_scenario missing.', 1;

DECLARE @KindTypeName sysname;
DECLARE @KindMaxLength int;
DECLARE @KindNullable bit;

SELECT
    @KindTypeName = ty.name,
    @KindMaxLength = c.max_length,
    @KindNullable = c.is_nullable
FROM sys.columns AS c
INNER JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
WHERE c.object_id = OBJECT_ID(@TableName) AND c.name = N'scenario_kind';

SELECT N'scenario_kind_column' AS section,
       N'scenario_kind' AS column_name,
       @KindTypeName AS type_name,
       @KindMaxLength AS max_length_bytes,
       CASE
           WHEN @KindMaxLength = -1 THEN N'MAX'
           WHEN @KindTypeName IN (N'nchar', N'nvarchar') THEN CAST(@KindMaxLength / 2 AS nvarchar(16))
           ELSE CAST(@KindMaxLength AS nvarchar(16))
       END AS max_characters_when_unicode_fixed,
       @KindNullable AS is_nullable,
       @LegacyBaseBytes AS legacy_base_required_bytes;

IF @KindTypeName IS NULL
    THROW 59802, N'scenario_kind column missing.', 1;

IF @KindTypeName NOT IN (N'nvarchar', N'nchar')
    THROW 59803, N'scenario_kind must be nvarchar/nchar for this migration.', 1;

IF @KindNullable = 1
    THROW 59804, N'scenario_kind must be NOT NULL.', 1;

IF @KindMaxLength <> -1 AND @KindMaxLength < @LegacyBaseBytes
    THROW 59805, N'scenario_kind byte capacity insufficient for N''LegacyBase''.', 1;

SELECT N'existing_check_constraint' AS section,
       cc.name AS constraint_name,
       cc.definition,
       cc.is_disabled,
       cc.is_not_trusted
FROM sys.check_constraints AS cc
WHERE cc.parent_object_id = OBJECT_ID(@TableName)
  AND cc.name = @ConstraintName;

DECLARE @ActualDefinition nvarchar(max) = (
    SELECT cc.definition
    FROM sys.check_constraints AS cc
    WHERE cc.parent_object_id = OBJECT_ID(@TableName) AND cc.name = @ConstraintName
);

IF @ActualDefinition IS NULL
    THROW 59806, N'CK_scenario_kind not found.', 1;

IF REPLACE(REPLACE(@ActualDefinition, N' ', N''), CHAR(9), N'') <>
   REPLACE(REPLACE(@ExpectedDefinition, N' ', N''), CHAR(9), N'')
BEGIN
    SELECT N'guard_failed' AS section,
           @ExpectedDefinition AS expected_definition,
           @ActualDefinition AS actual_definition;
    THROW 59807, N'CK_scenario_kind definition does not match confirmed baseline.', 1;
END

IF EXISTS (
    SELECT 1 FROM sys.check_constraints AS cc
    WHERE cc.parent_object_id = OBJECT_ID(@TableName) AND cc.name = @ConstraintName
      AND (cc.is_disabled = 1 OR cc.is_not_trusted = 1)
)
    THROW 59808, N'CK_scenario_kind must be enabled and trusted before migration.', 1;

SELECT N'distinct_scenario_kind_values' AS section,
       ps.scenario_kind,
       COUNT_BIG(*) AS row_count
FROM pt.pricing_scenario AS ps
GROUP BY ps.scenario_kind
ORDER BY ps.scenario_kind;

IF (SELECT COUNT_BIG(*) FROM pt.pricing_scenario WHERE scenario_kind = N'Base' AND deleted_at IS NULL) <> @ExpectedBaseCount
    THROW 59809, N'Unexpected Base scenario row count — resolve before migration.', 1;

IF (SELECT COUNT_BIG(*) FROM pt.pricing_scenario WHERE scenario_kind = N'Saved' AND deleted_at IS NULL) <> @ExpectedSavedCount
    THROW 59809, N'Unexpected Saved scenario row count — resolve before migration.', 1;

IF EXISTS (
    SELECT 1 FROM pt.pricing_scenario AS ps
    WHERE ps.scenario_kind NOT IN (N'Base', N'Saved')
)
    THROW 59809, N'Unexpected scenario_kind values present — resolve before migration.', 1;

SELECT N'pricing_scenario_triggers' AS section,
       tr.name AS trigger_name,
       tr.is_disabled
FROM sys.triggers AS tr
WHERE tr.parent_id = OBJECT_ID(@TableName)
  AND tr.is_ms_shipped = 0;

IF EXISTS (
    SELECT 1
    FROM sys.triggers AS tr
    WHERE tr.parent_id = OBJECT_ID(@TableName)
      AND tr.is_ms_shipped = 0
      AND tr.is_disabled = 0
)
    THROW 59809, N'Unexpected enabled triggers on pt.pricing_scenario.', 1;

SELECT N'base_unique_index_summary' AS section,
       i.name AS index_name,
       i.is_unique,
       i.is_disabled,
       i.has_filter,
       i.filter_definition,
       i.type_desc
FROM sys.indexes AS i
WHERE i.object_id = OBJECT_ID(@TableName) AND i.name = @IndexName;

IF NOT EXISTS (
    SELECT 1
    FROM sys.indexes AS i
    WHERE i.object_id = OBJECT_ID(@TableName)
      AND i.name = @IndexName
      AND i.is_unique = 1
      AND i.is_disabled = 0
      AND i.has_filter = 1
)
    THROW 59809, N'Filtered unique index missing or not enabled.', 1;

DECLARE @IndexFilter nvarchar(max) = (
    SELECT i.filter_definition
    FROM sys.indexes AS i
    WHERE i.object_id = OBJECT_ID(@TableName) AND i.name = @IndexName
);

IF REPLACE(REPLACE(ISNULL(@IndexFilter, N''), N' ', N''), CHAR(9), N'') <>
   REPLACE(REPLACE(@ExpectedIndexFilter, N' ', N''), CHAR(9), N'')
    THROW 59809, N'Filtered unique index filter_definition mismatch.', 1;

SELECT N'base_unique_index_key_columns' AS section,
       ic.key_ordinal,
       c.name AS column_name
FROM sys.indexes AS i
INNER JOIN sys.index_columns AS ic
    ON ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.is_included_column = 0
INNER JOIN sys.columns AS c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
WHERE i.object_id = OBJECT_ID(@TableName) AND i.name = @IndexName
ORDER BY ic.key_ordinal;

IF (
    SELECT STRING_AGG(c.name, N',') WITHIN GROUP (ORDER BY ic.key_ordinal)
    FROM sys.indexes AS i
    INNER JOIN sys.index_columns AS ic
        ON ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.is_included_column = 0
    INNER JOIN sys.columns AS c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
    WHERE i.object_id = OBJECT_ID(@TableName) AND i.name = @IndexName
) <> N'case_id'
    THROW 59809, N'Filtered unique index key columns must be case_id only.', 1;

SELECT N'base_unique_index_included_columns' AS section,
       ic.index_column_id,
       c.name AS included_column_name
FROM sys.indexes AS i
INNER JOIN sys.index_columns AS ic
    ON ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.is_included_column = 1
INNER JOIN sys.columns AS c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
WHERE i.object_id = OBJECT_ID(@TableName) AND i.name = @IndexName
ORDER BY ic.index_column_id;

SELECT N'planned_migration' AS section,
       @NewDefinitionSummary AS replacement_check,
       N'No column or index DDL — CHECK constraint replacement only' AS ddl_scope;