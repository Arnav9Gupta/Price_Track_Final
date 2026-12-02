/*
  local_dev_master_selling_price_seed_preview.sql — READ-ONLY (PriceTrack_Dev).
  96 Live combinations; selling price from existing price_per_hour or illustrative cost × multiplier.
  Onshore × 1.95, Offshore × 2.1 (synthetic MVP — not company policy).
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

DECLARE @has_price int = CASE WHEN COL_LENGTH(N'pt.master_cost_rate', N'price_per_hour') IS NOT NULL THEN 1 ELSE 0 END;
DECLARE @has_cost int = CASE WHEN COL_LENGTH(N'pt.master_cost_rate', N'cost_per_hour') IS NOT NULL THEN 1 ELSE 0 END;
DECLARE @sql nvarchar(max);

SELECT
    @has_cost AS cost_per_hour_present,
    @has_price AS price_per_hour_present,
    CASE WHEN @has_price = 0 THEN N'Run local_dev_master_price_column_apply.sql before APPLY seed' ELSE N'price_per_hour present' END AS price_column_note;

IF @has_cost = 0
BEGIN
    SELECT N'cost_per_hour missing — cannot propose selling prices' AS blocker;
    RETURN;
END;

SET @sql = N'SELECT COUNT_BIG(*) AS master_row_count FROM pt.master_cost_rate;';
EXEC sys.sp_executesql @sql;

IF OBJECT_ID(N'tempdb..#grid') IS NOT NULL DROP TABLE #grid;
CREATE TABLE #grid (
    delivery_side NVARCHAR(12) NOT NULL,
    category_snapshot NVARCHAR(128) NOT NULL,
    role_ref NVARCHAR(128) NOT NULL,
    experience_snapshot NVARCHAR(128) NOT NULL,
    PRIMARY KEY (delivery_side, category_snapshot, role_ref, experience_snapshot)
);
INSERT INTO #grid VALUES
(N'Onshore', N'Analytics', N'Analyst', N'0-2 yrs'),
(N'Onshore', N'Analytics', N'Analyst', N'3-5 yrs'),
(N'Onshore', N'Analytics', N'Analyst', N'6-9 yrs'),
(N'Onshore', N'Analytics', N'Analyst', N'10+ yrs'),
(N'Onshore', N'Analytics', N'Senior Analyst', N'0-2 yrs'),
(N'Onshore', N'Analytics', N'Senior Analyst', N'3-5 yrs'),
(N'Onshore', N'Analytics', N'Senior Analyst', N'6-9 yrs'),
(N'Onshore', N'Analytics', N'Senior Analyst', N'10+ yrs'),
(N'Onshore', N'Analytics', N'Lead Analyst', N'0-2 yrs'),
(N'Onshore', N'Analytics', N'Lead Analyst', N'3-5 yrs'),
(N'Onshore', N'Analytics', N'Lead Analyst', N'6-9 yrs'),
(N'Onshore', N'Analytics', N'Lead Analyst', N'10+ yrs'),
(N'Onshore', N'Data Engineering', N'Analyst', N'0-2 yrs'),
(N'Onshore', N'Data Engineering', N'Analyst', N'3-5 yrs'),
(N'Onshore', N'Data Engineering', N'Analyst', N'6-9 yrs'),
(N'Onshore', N'Data Engineering', N'Analyst', N'10+ yrs'),
(N'Onshore', N'Data Engineering', N'Senior Analyst', N'0-2 yrs'),
(N'Onshore', N'Data Engineering', N'Senior Analyst', N'3-5 yrs'),
(N'Onshore', N'Data Engineering', N'Senior Analyst', N'6-9 yrs'),
(N'Onshore', N'Data Engineering', N'Senior Analyst', N'10+ yrs'),
(N'Onshore', N'Data Engineering', N'Lead Analyst', N'0-2 yrs'),
(N'Onshore', N'Data Engineering', N'Lead Analyst', N'3-5 yrs'),
(N'Onshore', N'Data Engineering', N'Lead Analyst', N'6-9 yrs'),
(N'Onshore', N'Data Engineering', N'Lead Analyst', N'10+ yrs'),
(N'Onshore', N'BI', N'Analyst', N'0-2 yrs'),
(N'Onshore', N'BI', N'Analyst', N'3-5 yrs'),
(N'Onshore', N'BI', N'Analyst', N'6-9 yrs'),
(N'Onshore', N'BI', N'Analyst', N'10+ yrs'),
(N'Onshore', N'BI', N'Senior Analyst', N'0-2 yrs'),
(N'Onshore', N'BI', N'Senior Analyst', N'3-5 yrs'),
(N'Onshore', N'BI', N'Senior Analyst', N'6-9 yrs'),
(N'Onshore', N'BI', N'Senior Analyst', N'10+ yrs'),
(N'Onshore', N'BI', N'Lead Analyst', N'0-2 yrs'),
(N'Onshore', N'BI', N'Lead Analyst', N'3-5 yrs'),
(N'Onshore', N'BI', N'Lead Analyst', N'6-9 yrs'),
(N'Onshore', N'BI', N'Lead Analyst', N'10+ yrs'),
(N'Onshore', N'AIML', N'Analyst', N'0-2 yrs'),
(N'Onshore', N'AIML', N'Analyst', N'3-5 yrs'),
(N'Onshore', N'AIML', N'Analyst', N'6-9 yrs'),
(N'Onshore', N'AIML', N'Analyst', N'10+ yrs'),
(N'Onshore', N'AIML', N'Senior Analyst', N'0-2 yrs'),
(N'Onshore', N'AIML', N'Senior Analyst', N'3-5 yrs'),
(N'Onshore', N'AIML', N'Senior Analyst', N'6-9 yrs'),
(N'Onshore', N'AIML', N'Senior Analyst', N'10+ yrs'),
(N'Onshore', N'AIML', N'Lead Analyst', N'0-2 yrs'),
(N'Onshore', N'AIML', N'Lead Analyst', N'3-5 yrs'),
(N'Onshore', N'AIML', N'Lead Analyst', N'6-9 yrs'),
(N'Onshore', N'AIML', N'Lead Analyst', N'10+ yrs'),
(N'Offshore', N'Analytics', N'Analyst', N'0-2 yrs'),
(N'Offshore', N'Analytics', N'Analyst', N'3-5 yrs'),
(N'Offshore', N'Analytics', N'Analyst', N'6-9 yrs'),
(N'Offshore', N'Analytics', N'Analyst', N'10+ yrs'),
(N'Offshore', N'Analytics', N'Senior Analyst', N'0-2 yrs'),
(N'Offshore', N'Analytics', N'Senior Analyst', N'3-5 yrs'),
(N'Offshore', N'Analytics', N'Senior Analyst', N'6-9 yrs'),
(N'Offshore', N'Analytics', N'Senior Analyst', N'10+ yrs'),
(N'Offshore', N'Analytics', N'Lead Analyst', N'0-2 yrs'),
(N'Offshore', N'Analytics', N'Lead Analyst', N'3-5 yrs'),
(N'Offshore', N'Analytics', N'Lead Analyst', N'6-9 yrs'),
(N'Offshore', N'Analytics', N'Lead Analyst', N'10+ yrs'),
(N'Offshore', N'Data Engineering', N'Analyst', N'0-2 yrs'),
(N'Offshore', N'Data Engineering', N'Analyst', N'3-5 yrs'),
(N'Offshore', N'Data Engineering', N'Analyst', N'6-9 yrs'),
(N'Offshore', N'Data Engineering', N'Analyst', N'10+ yrs'),
(N'Offshore', N'Data Engineering', N'Senior Analyst', N'0-2 yrs'),
(N'Offshore', N'Data Engineering', N'Senior Analyst', N'3-5 yrs'),
(N'Offshore', N'Data Engineering', N'Senior Analyst', N'6-9 yrs'),
(N'Offshore', N'Data Engineering', N'Senior Analyst', N'10+ yrs'),
(N'Offshore', N'Data Engineering', N'Lead Analyst', N'0-2 yrs'),
(N'Offshore', N'Data Engineering', N'Lead Analyst', N'3-5 yrs'),
(N'Offshore', N'Data Engineering', N'Lead Analyst', N'6-9 yrs'),
(N'Offshore', N'Data Engineering', N'Lead Analyst', N'10+ yrs'),
(N'Offshore', N'BI', N'Analyst', N'0-2 yrs'),
(N'Offshore', N'BI', N'Analyst', N'3-5 yrs'),
(N'Offshore', N'BI', N'Analyst', N'6-9 yrs'),
(N'Offshore', N'BI', N'Analyst', N'10+ yrs'),
(N'Offshore', N'BI', N'Senior Analyst', N'0-2 yrs'),
(N'Offshore', N'BI', N'Senior Analyst', N'3-5 yrs'),
(N'Offshore', N'BI', N'Senior Analyst', N'6-9 yrs'),
(N'Offshore', N'BI', N'Senior Analyst', N'10+ yrs'),
(N'Offshore', N'BI', N'Lead Analyst', N'0-2 yrs'),
(N'Offshore', N'BI', N'Lead Analyst', N'3-5 yrs'),
(N'Offshore', N'BI', N'Lead Analyst', N'6-9 yrs'),
(N'Offshore', N'BI', N'Lead Analyst', N'10+ yrs'),
(N'Offshore', N'AIML', N'Analyst', N'0-2 yrs'),
(N'Offshore', N'AIML', N'Analyst', N'3-5 yrs'),
(N'Offshore', N'AIML', N'Analyst', N'6-9 yrs'),
(N'Offshore', N'AIML', N'Analyst', N'10+ yrs'),
(N'Offshore', N'AIML', N'Senior Analyst', N'0-2 yrs'),
(N'Offshore', N'AIML', N'Senior Analyst', N'3-5 yrs'),
(N'Offshore', N'AIML', N'Senior Analyst', N'6-9 yrs'),
(N'Offshore', N'AIML', N'Senior Analyst', N'10+ yrs'),
(N'Offshore', N'AIML', N'Lead Analyst', N'0-2 yrs'),
(N'Offshore', N'AIML', N'Lead Analyst', N'3-5 yrs'),
(N'Offshore', N'AIML', N'Lead Analyst', N'6-9 yrs'),
(N'Offshore', N'AIML', N'Lead Analyst', N'10+ yrs');

SELECT COUNT_BIG(*) AS grid_rows FROM #grid;
SELECT
    SUM(CASE WHEN delivery_side = N'Onshore' THEN 1 ELSE 0 END) AS onshore_grid_rows,
    SUM(CASE WHEN delivery_side = N'Offshore' THEN 1 ELSE 0 END) AS offshore_grid_rows
FROM #grid;

IF @has_price = 1
BEGIN
    SET @sql = N'
SELECT
    g.delivery_side,
    g.category_snapshot,
    g.role_ref,
    g.experience_snapshot,
    m.cost_per_hour,
    m.price_per_hour AS existing_price,
    CASE
        WHEN m.price_per_hour IS NOT NULL THEN m.price_per_hour
        WHEN m.cost_per_hour IS NOT NULL AND g.delivery_side = N''Onshore'' THEN CAST(ROUND(m.cost_per_hour * CAST(1.95 AS DECIMAL(19,6)), 2) AS DECIMAL(19,6))
        WHEN m.cost_per_hour IS NOT NULL AND g.delivery_side = N''Offshore'' THEN CAST(ROUND(m.cost_per_hour * CAST(2.1 AS DECIMAL(19,6)), 2) AS DECIMAL(19,6))
        ELSE NULL
    END AS proposed_price,
    CASE
        WHEN m.price_per_hour IS NOT NULL THEN N''Configured in master''
        WHEN m.cost_per_hour IS NULL THEN N''Missing reference cost — no selling price proposed''
        WHEN g.delivery_side = N''Onshore'' THEN N''Synthetic: cost × 1.95''
        ELSE N''Synthetic: cost × 2.1''
    END AS derivation
FROM #grid AS g
LEFT JOIN pt.master_cost_rate AS m
    ON m.delivery_side = g.delivery_side AND m.category_snapshot = g.category_snapshot
    AND m.role_ref = g.role_ref AND m.experience_snapshot = g.experience_snapshot
ORDER BY g.delivery_side, g.category_snapshot, g.role_ref, g.experience_snapshot;

SELECT COUNT_BIG(*) AS insertable_prices
FROM #grid AS g
INNER JOIN pt.master_cost_rate AS m
    ON m.delivery_side = g.delivery_side AND m.category_snapshot = g.category_snapshot
    AND m.role_ref = g.role_ref AND m.experience_snapshot = g.experience_snapshot
WHERE m.cost_per_hour IS NOT NULL AND m.price_per_hour IS NULL;';
END
ELSE
BEGIN
    SET @sql = N'
SELECT
    g.delivery_side,
    g.category_snapshot,
    g.role_ref,
    g.experience_snapshot,
    m.cost_per_hour,
    CAST(NULL AS DECIMAL(19,6)) AS existing_price,
    CASE
        WHEN m.cost_per_hour IS NOT NULL AND g.delivery_side = N''Onshore'' THEN CAST(ROUND(m.cost_per_hour * CAST(1.95 AS DECIMAL(19,6)), 2) AS DECIMAL(19,6))
        WHEN m.cost_per_hour IS NOT NULL AND g.delivery_side = N''Offshore'' THEN CAST(ROUND(m.cost_per_hour * CAST(2.1 AS DECIMAL(19,6)), 2) AS DECIMAL(19,6))
        ELSE NULL
    END AS proposed_price,
    CASE
        WHEN m.cost_per_hour IS NULL THEN N''Missing reference cost — no selling price proposed''
        WHEN g.delivery_side = N''Onshore'' THEN N''Synthetic: cost × 1.95 (price column not added yet)''
        ELSE N''Synthetic: cost × 2.1 (price column not added yet)''
    END AS derivation
FROM #grid AS g
LEFT JOIN pt.master_cost_rate AS m
    ON m.delivery_side = g.delivery_side AND m.category_snapshot = g.category_snapshot
    AND m.role_ref = g.role_ref AND m.experience_snapshot = g.experience_snapshot
ORDER BY g.delivery_side, g.category_snapshot, g.role_ref, g.experience_snapshot;';
END

EXEC sys.sp_executesql @sql;
DROP TABLE #grid;
