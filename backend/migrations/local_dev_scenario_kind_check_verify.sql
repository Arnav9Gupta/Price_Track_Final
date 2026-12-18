/*
  local_dev_scenario_kind_check_verify.sql
  READ-ONLY — verify CK_scenario_kind and UX_pricing_scenario_one_base_per_case
  after dry-run rollback or commit.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59830, N'This script must run on PriceTrack_Dev only.', 1;

DECLARE @IndexName sysname = N'UX_pricing_scenario_one_base_per_case';
DECLARE @LegacyBaseBytes int = DATALENGTH(CAST(N'LegacyBase' AS nvarchar(16)));
DECLARE @KindMaxLength int = (
    SELECT c.max_length
    FROM sys.columns AS c
    WHERE c.object_id = OBJECT_ID(N'pt.pricing_scenario') AND c.name = N'scenario_kind'
);

SELECT N'scenario_kind_capacity' AS section,
       @KindMaxLength AS max_length_bytes,
       CASE WHEN @KindMaxLength = -1 THEN 1 ELSE CASE WHEN @KindMaxLength >= @LegacyBaseBytes THEN 1 ELSE 0 END END AS legacy_base_fits_bytes;

SELECT N'check_constraint_state' AS section,
       cc.name,
       cc.definition,
       cc.is_disabled,
       cc.is_not_trusted
FROM sys.check_constraints AS cc
WHERE cc.parent_object_id = OBJECT_ID(N'pt.pricing_scenario')
  AND cc.name = N'CK_scenario_kind';

SELECT N'base_unique_index_summary' AS section,
       i.name,
       i.is_unique,
       i.is_disabled,
       i.has_filter,
       i.filter_definition
FROM sys.indexes AS i
WHERE i.object_id = OBJECT_ID(N'pt.pricing_scenario') AND i.name = @IndexName;

SELECT N'base_unique_index_key_columns' AS section,
       ic.key_ordinal,
       c.name AS column_name
FROM sys.indexes AS i
INNER JOIN sys.index_columns AS ic
    ON ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.is_included_column = 0
INNER JOIN sys.columns AS c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
WHERE i.object_id = OBJECT_ID(N'pt.pricing_scenario') AND i.name = @IndexName
ORDER BY ic.key_ordinal;

SELECT N'base_unique_index_included_columns' AS section,
       ic.index_column_id,
       c.name AS included_column_name
FROM sys.indexes AS i
INNER JOIN sys.index_columns AS ic
    ON ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.is_included_column = 1
INNER JOIN sys.columns AS c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
WHERE i.object_id = OBJECT_ID(N'pt.pricing_scenario') AND i.name = @IndexName
ORDER BY ic.index_column_id;

SELECT N'pricing_scenario_triggers' AS section,
       tr.name,
       tr.is_disabled
FROM sys.triggers AS tr
WHERE tr.parent_id = OBJECT_ID(N'pt.pricing_scenario') AND tr.is_ms_shipped = 0;

SELECT N'distinct_scenario_kind_values' AS section, ps.scenario_kind, COUNT_BIG(*) AS row_count
FROM pt.pricing_scenario AS ps
GROUP BY ps.scenario_kind
ORDER BY ps.scenario_kind;