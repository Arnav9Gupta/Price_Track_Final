/*
  local_dev_scenario_kind_check_verify.sql
  READ-ONLY — verify CK_scenario_kind after dry-run rollback or commit.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59830, N'This script must run on PriceTrack_Dev only.', 1;

SELECT N'check_constraint_state' AS section,
       cc.name,
       cc.definition,
       cc.is_disabled,
       cc.is_not_trusted
FROM sys.check_constraints AS cc
WHERE cc.parent_object_id = OBJECT_ID(N'pt.pricing_scenario')
  AND cc.name = N'CK_scenario_kind';

SELECT N'legacy_base_insert_probe_note' AS section,
       N'If definition includes LegacyBase and is trusted, reclassify apply may proceed' AS message;

SELECT N'base_unique_index_state' AS section,
       i.name,
       i.is_unique,
       i.is_disabled,
       i.has_filter,
       i.filter_definition,
       STRING_AGG(c.name, N', ') WITHIN GROUP (ORDER BY ic.key_ordinal) AS key_columns
FROM sys.indexes AS i
INNER JOIN sys.index_columns AS ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id
INNER JOIN sys.columns AS c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
WHERE i.object_id = OBJECT_ID(N'pt.pricing_scenario')
  AND i.name = N'UX_pricing_scenario_one_base_per_case'
GROUP BY i.name, i.is_unique, i.is_disabled, i.has_filter, i.filter_definition;

SELECT N'distinct_scenario_kind_values' AS section, ps.scenario_kind, COUNT_BIG(*) AS row_count
FROM pt.pricing_scenario AS ps
GROUP BY ps.scenario_kind
ORDER BY ps.scenario_kind;