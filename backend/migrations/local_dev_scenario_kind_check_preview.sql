/*
  local_dev_scenario_kind_check_preview.sql
  READ-ONLY — extend CK_scenario_kind on pt.pricing_scenario to permit LegacyBase.
  Cursor does not execute this script.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59800, N'This script must run on PriceTrack_Dev only.', 1;

DECLARE @TableName sysname = N'pt.pricing_scenario';
DECLARE @ConstraintName sysname = N'CK_scenario_kind';
DECLARE @ExpectedDefinition nvarchar(max) = N'([scenario_kind]=N''Saved'' OR [scenario_kind]=N''Base'')';
DECLARE @NewDefinitionSummary nvarchar(max) = N'CHECK (scenario_kind IN (N''Base'', N''Saved'', N''LegacyBase''))';

IF OBJECT_ID(@TableName, N'U') IS NULL
    THROW 59801, N'pt.pricing_scenario missing.', 1;

SELECT N'scenario_kind_column' AS section,
       c.name,
       ty.name AS type_name,
       c.max_length,
       c.is_nullable
FROM sys.columns AS c
INNER JOIN sys.types AS ty ON ty.user_type_id = c.user_type_id
WHERE c.object_id = OBJECT_ID(@TableName) AND c.name = N'scenario_kind';

IF COL_LENGTH(N'pt.pricing_scenario', N'scenario_kind') IS NULL
    THROW 59802, N'scenario_kind column missing.', 1;

IF DATALENGTH(N'LegacyBase') / 2 > (
    SELECT c.max_length
    FROM sys.columns AS c
    WHERE c.object_id = OBJECT_ID(@TableName) AND c.name = N'scenario_kind'
)
    THROW 59803, N'scenario_kind column cannot store N''LegacyBase''.', 1;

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
    THROW 59804, N'CK_scenario_kind not found.', 1;

IF REPLACE(REPLACE(@ActualDefinition, N' ', N''), CHAR(9), N'') <>
   REPLACE(REPLACE(@ExpectedDefinition, N' ', N''), CHAR(9), N'')
BEGIN
    SELECT N'guard_failed' AS section,
           @ExpectedDefinition AS expected_definition,
           @ActualDefinition AS actual_definition;
    THROW 59805, N'CK_scenario_kind definition does not match confirmed baseline.', 1;
END

IF EXISTS (
    SELECT 1 FROM sys.check_constraints AS cc
    WHERE cc.parent_object_id = OBJECT_ID(@TableName) AND cc.name = @ConstraintName
      AND (cc.is_disabled = 1 OR cc.is_not_trusted = 1)
)
    THROW 59806, N'CK_scenario_kind must be enabled and trusted before migration.', 1;

SELECT N'distinct_scenario_kind_values' AS section,
       ps.scenario_kind,
       COUNT_BIG(*) AS row_count
FROM pt.pricing_scenario AS ps
GROUP BY ps.scenario_kind
ORDER BY ps.scenario_kind;

IF EXISTS (
    SELECT 1 FROM pt.pricing_scenario AS ps
    WHERE ps.scenario_kind NOT IN (N'Base', N'Saved')
)
    THROW 59807, N'Unexpected scenario_kind values present — resolve before migration.', 1;

SELECT N'pricing_scenario_triggers' AS section,
       tr.name AS trigger_name,
       tr.is_disabled
FROM sys.triggers AS tr
WHERE tr.parent_id = OBJECT_ID(@TableName);

SELECT N'base_unique_index' AS section,
       i.name,
       i.is_unique,
       i.is_disabled,
       i.has_filter,
       i.filter_definition,
       STRING_AGG(c.name, N', ') WITHIN GROUP (ORDER BY ic.key_ordinal) AS key_columns
FROM sys.indexes AS i
INNER JOIN sys.index_columns AS ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id
INNER JOIN sys.columns AS c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
WHERE i.object_id = OBJECT_ID(@TableName)
  AND i.name = N'UX_pricing_scenario_one_base_per_case'
GROUP BY i.name, i.is_unique, i.is_disabled, i.has_filter, i.filter_definition;

SELECT N'planned_migration' AS section,
       @NewDefinitionSummary AS replacement_check,
       N'Drop CK_scenario_kind and recreate WITH CHECK inside guarded apply script' AS apply_note;