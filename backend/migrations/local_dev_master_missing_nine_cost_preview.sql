/*
  READ-ONLY — nine missing reference COST combinations (not in the 87-row synthetic seed).
  Illustrative development-only values: Lead BI uses Senior BI + 15% premium; Offshore AIML Lead 10+ uses 6–9 band + 10%.
*/
SET NOCOUNT ON;

SELECT DB_NAME() AS current_database;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS blocker;
    RETURN;
END;

IF OBJECT_ID(N'pt.master_cost_rate', N'U') IS NULL
BEGIN
    SELECT N'pt.master_cost_rate missing' AS blocker;
    RETURN;
END;

IF COL_LENGTH(N'pt.master_cost_rate', N'cost_per_hour') IS NULL
BEGIN
    SELECT N'cost_per_hour missing on pt.master_cost_rate — cannot derive proposals' AS blocker;
    RETURN;
END;

DECLARE @sql nvarchar(max);
SET @sql = N'SELECT COUNT_BIG(*) AS master_row_count FROM pt.master_cost_rate;';
EXEC sys.sp_executesql @sql;

DECLARE @proposed TABLE (
    delivery_side NVARCHAR(12),
    category_snapshot NVARCHAR(128),
    role_ref NVARCHAR(128),
    experience_snapshot NVARCHAR(128),
    proposed_cost DECIMAL(19, 6),
    derivation NVARCHAR(512)
);

INSERT INTO @proposed (
    delivery_side, category_snapshot, role_ref, experience_snapshot, proposed_cost, derivation
) VALUES
(N'Onshore', N'BI', N'Lead Analyst', N'0-2 yrs', NULL, N'Senior BI 0-2 not in prototype — illustrative +15% over Senior BI Analyst proxy'),
(N'Onshore', N'BI', N'Lead Analyst', N'3-5 yrs', NULL, N'Prototype gap — derive from Senior BI 3-5 × 1.15 after Senior band lookup'),
(N'Onshore', N'BI', N'Lead Analyst', N'6-9 yrs', NULL, N'Derive Senior BI 6-9 × 1.15'),
(N'Onshore', N'BI', N'Lead Analyst', N'10+ yrs', NULL, N'Derive Senior BI 10+ × 1.15'),
(N'Offshore', N'BI', N'Lead Analyst', N'0-2 yrs', NULL, N'Offshore Senior BI proxy × 1.15'),
(N'Offshore', N'BI', N'Lead Analyst', N'3-5 yrs', NULL, N'Offshore Senior BI proxy × 1.15'),
(N'Offshore', N'BI', N'Lead Analyst', N'6-9 yrs', NULL, N'Offshore Senior BI proxy × 1.15'),
(N'Offshore', N'BI', N'Lead Analyst', N'10+ yrs', NULL, N'Offshore Senior BI proxy × 1.15'),
(N'Offshore', N'AIML', N'Lead Analyst', N'10+ yrs', NULL, N'Prototype missing Offshore Principal 10+ — illustrative +10% over 6–9 Lead band');

UPDATE p
SET proposed_cost = ROUND(m.cost_per_hour * CAST(1.15 AS DECIMAL(19, 6)), 2)
FROM @proposed AS p
INNER JOIN pt.master_cost_rate AS m
    ON m.delivery_side = p.delivery_side
   AND m.category_snapshot = N'BI'
   AND m.role_ref = N'Senior Analyst'
   AND m.experience_snapshot = p.experience_snapshot
WHERE p.category_snapshot = N'BI';

UPDATE p
SET proposed_cost = ROUND(m.cost_per_hour * CAST(1.10 AS DECIMAL(19, 6)), 2)
FROM @proposed AS p
INNER JOIN pt.master_cost_rate AS m
    ON m.delivery_side = N'Offshore'
   AND m.category_snapshot = N'AIML'
   AND m.role_ref = N'Lead Analyst'
   AND m.experience_snapshot = N'6-9 yrs'
WHERE p.delivery_side = N'Offshore'
  AND p.category_snapshot = N'AIML'
  AND p.experience_snapshot = N'10+ yrs';

SELECT * FROM @proposed ORDER BY delivery_side, category_snapshot, experience_snapshot;

SELECT COUNT_BIG(*) AS already_present
FROM pt.master_cost_rate AS m
WHERE EXISTS (
    SELECT 1
    FROM @proposed AS p
    WHERE p.delivery_side = m.delivery_side
      AND p.category_snapshot = m.category_snapshot
      AND p.role_ref = m.role_ref
      AND p.experience_snapshot = m.experience_snapshot
);

SELECT
    9 AS proposed_insert_rows,
    (SELECT COUNT_BIG(*) FROM @proposed WHERE proposed_cost IS NULL) AS rows_missing_derivation,
    96 AS target_master_total_after_apply;