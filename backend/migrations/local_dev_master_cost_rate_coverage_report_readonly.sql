/*
  local_dev_master_cost_rate_coverage_report_readonly.sql
  READ-ONLY — full Live 96-combination coverage vs pt.master_cost_rate (PriceTrack_Dev).
  PriceTrack_Dev verification (Steps 155D.1–155D.3): 96 master rows, 0 missing, 0 duplicates.
*/
SET NOCOUNT ON;
IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;
IF OBJECT_ID(N'pt.master_cost_rate', N'U') IS NULL
BEGIN
    SELECT N'pt.master_cost_rate missing' AS blocker;
    RETURN;
END;

DECLARE @expected_grid TABLE (
    delivery_side NVARCHAR(12) NOT NULL,
    category_snapshot NVARCHAR(128) NOT NULL,
    role_ref NVARCHAR(128) NOT NULL,
    experience_snapshot NVARCHAR(128) NOT NULL,
    PRIMARY KEY (delivery_side, category_snapshot, role_ref, experience_snapshot)
);

INSERT INTO @expected_grid (delivery_side, category_snapshot, role_ref, experience_snapshot)
VALUES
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

SELECT COUNT_BIG(*) AS expected_combinations FROM @expected_grid;
SELECT COUNT_BIG(*) AS master_rows FROM pt.master_cost_rate;
SELECT delivery_side, COUNT_BIG(*) AS expected_count FROM @expected_grid GROUP BY delivery_side ORDER BY delivery_side;
SELECT delivery_side, COUNT_BIG(*) AS master_count FROM pt.master_cost_rate GROUP BY delivery_side ORDER BY delivery_side;

SELECT
    SUM(CASE WHEN m.cost_per_hour IS NOT NULL THEN 1 ELSE 0 END) AS valid_cost_rows,
    SUM(CASE WHEN m.cost_per_hour IS NULL THEN 1 ELSE 0 END) AS missing_cost_rows,
    COUNT_BIG(*) AS expected_rows
FROM @expected_grid g
LEFT JOIN pt.master_cost_rate m
  ON m.delivery_side = g.delivery_side
 AND LTRIM(RTRIM(m.category_snapshot)) = g.category_snapshot
 AND LTRIM(RTRIM(m.role_ref)) = g.role_ref
 AND REPLACE(LTRIM(RTRIM(m.experience_snapshot)), NCHAR(8211), N'-') = g.experience_snapshot;

SELECT g.delivery_side, g.category_snapshot, g.role_ref, g.experience_snapshot, m.cost_per_hour, N'missing' AS coverage_status
FROM @expected_grid g
LEFT JOIN pt.master_cost_rate m
  ON m.delivery_side = g.delivery_side
 AND LTRIM(RTRIM(m.category_snapshot)) = g.category_snapshot
 AND LTRIM(RTRIM(m.role_ref)) = g.role_ref
 AND REPLACE(LTRIM(RTRIM(m.experience_snapshot)), NCHAR(8211), N'-') = g.experience_snapshot
WHERE m.cost_per_hour IS NULL
ORDER BY g.delivery_side, g.category_snapshot, g.role_ref, g.experience_snapshot;

SELECT delivery_side, category_snapshot, role_ref, experience_snapshot, COUNT(*) AS duplicate_rows
FROM pt.master_cost_rate
GROUP BY delivery_side, category_snapshot, role_ref, experience_snapshot
HAVING COUNT(*) > 1;

SELECT COUNT(*) AS null_costs FROM pt.master_cost_rate WHERE cost_per_hour IS NULL;
SELECT COUNT(*) AS zero_costs FROM pt.master_cost_rate WHERE cost_per_hour = 0;
SELECT COUNT(*) AS negative_costs FROM pt.master_cost_rate WHERE cost_per_hour < 0;
SELECT COUNT(*) AS open_transactions FROM sys.dm_tran_active_transactions;
