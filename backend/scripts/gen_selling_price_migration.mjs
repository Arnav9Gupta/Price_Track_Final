import fs from 'node:fs';
import path from 'node:path';

const SIDES = ['Onshore', 'Offshore'];
const CATEGORIES = ['Analytics', 'Data Engineering', 'BI', 'AIML'];
const ROLES = ['Analyst', 'Senior Analyst', 'Lead Analyst'];
const EXPERIENCE = ['0-2 yrs', '3-5 yrs', '6-9 yrs', '10+ yrs'];

const rows = [];
for (const side of SIDES) {
  for (const cat of CATEGORIES) {
    for (const role of ROLES) {
      for (const exp of EXPERIENCE) {
        rows.push({ side, cat, role, exp });
      }
    }
  }
}

const gridValues = rows.map((r) => `(N'${r.side}', N'${r.cat}', N'${r.role}', N'${r.exp}')`).join(',\n');

const preview = `/*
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
${gridValues};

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
`;

const apply = `/*
  local_dev_master_selling_price_seed_apply.sql — STANDALONE APPLY (PriceTrack_Dev).
  Populates NULL price_per_hour from cost × multiplier; does not overwrite existing prices.
*/
SET NOCOUNT ON;
DECLARE @CONFIRM_APPLY bit = 0;

IF DB_NAME() <> N'PriceTrack_Dev' THROW 60000, N'PriceTrack_Dev only.', 1;
IF OBJECT_ID(N'pt.master_cost_rate', N'U') IS NULL THROW 60001, N'pt.master_cost_rate missing.', 1;
IF COL_LENGTH(N'pt.master_cost_rate', N'price_per_hour') IS NULL THROW 60002, N'Run local_dev_master_price_column_apply.sql first.', 1;
IF COL_LENGTH(N'pt.master_cost_rate', N'cost_per_hour') IS NULL THROW 60003, N'cost_per_hour missing.', 1;

SELECT @CONFIRM_APPLY AS confirm_apply_flag;
IF @CONFIRM_APPLY = 0
BEGIN
    SELECT N'No changes' AS transaction_status, 0 AS rows_updated;
    RETURN;
END;

DECLARE @master_rows bigint;
DECLARE @rows_with_price_before bigint;
DECLARE @rows_updated bigint = 0;
DECLARE @sql nvarchar(max);

SET @sql = N'SELECT @b = COUNT_BIG(*) FROM pt.master_cost_rate;';
EXEC sys.sp_executesql @sql, N'@b bigint OUTPUT', @b = @master_rows OUTPUT;

SET @sql = N'SELECT @b = SUM(CASE WHEN price_per_hour IS NOT NULL THEN 1 ELSE 0 END) FROM pt.master_cost_rate;';
EXEC sys.sp_executesql @sql, N'@b bigint OUTPUT', @b = @rows_with_price_before OUTPUT;

BEGIN TRY
    BEGIN TRANSACTION;

    SET @sql = N'
    UPDATE m
    SET price_per_hour = CASE
            WHEN m.delivery_side = N''Onshore'' THEN CAST(ROUND(m.cost_per_hour * CAST(1.95 AS DECIMAL(19,6)), 2) AS DECIMAL(19,6))
            ELSE CAST(ROUND(m.cost_per_hour * CAST(2.1 AS DECIMAL(19,6)), 2) AS DECIMAL(19,6))
        END,
        updated_at = SYSUTCDATETIME()
    FROM pt.master_cost_rate AS m
    WHERE m.cost_per_hour IS NOT NULL AND m.price_per_hour IS NULL;';
    EXEC sys.sp_executesql @sql;
    SET @rows_updated = @@ROWCOUNT;

    COMMIT TRANSACTION;

    SELECT
        N'Committed' AS transaction_status,
        @rows_updated AS rows_updated,
        @rows_with_price_before AS rows_with_price_before,
        @master_rows AS master_row_count_after;

    SET @sql = N'SELECT SUM(CASE WHEN price_per_hour IS NOT NULL THEN 1 ELSE 0 END) AS rows_with_price_after FROM pt.master_cost_rate;';
    EXEC sys.sp_executesql @sql;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
`;

const root = path.resolve(import.meta.dirname, '..', 'migrations');
fs.writeFileSync(path.join(root, 'local_dev_master_selling_price_seed_preview.sql'), preview);
fs.writeFileSync(path.join(root, 'local_dev_master_selling_price_seed_apply.sql'), apply);
console.log('Wrote selling price preview/apply SQL (96 grid rows).');