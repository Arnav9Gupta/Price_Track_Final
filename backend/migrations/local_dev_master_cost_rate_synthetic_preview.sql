/*
  local_dev_master_cost_rate_synthetic_preview.sql
  READ-ONLY — PriceTrack_Dev synthetic Pricing Master proposal (no INSERT/UPDATE/DELETE).

  Live roster: 2 x 4 x 3 x 4 = 96 combinations. As of PriceTrack_Dev verification (Steps 155D.1–155D.3),
  all 96 normalized keys exist in pt.master_cost_rate — synthetic_ref_cost NULL rows below are historical
  prototype-mapping notes only, not gaps in the deployed database.
  Analytics: Live roles match prototype Analytics roles.
  Data Engineering: Analyst→Engineer, Senior Analyst→Senior Engineer, Lead Analyst→Architect.
  BI: Analyst→BI Developer, Senior Analyst→BI Lead, Lead Analyst→(no prototype role — DB has authoritative rates).
  AIML: Analyst→ML Engineer, Senior Analyst→Data Scientist, Lead Analyst→Principal (category AI/ML in prototype).
  Experience: Live hyphen labels map to prototype en-dash (0-2 yrs → 0–2 yrs).
  Rows with synthetic_ref_cost NULL below are prototype-mapping gaps only; PriceTrack_Dev master_cost_rate is complete (96 rows).

  Next step: local_dev_master_cost_rate_synthetic_apply.sql (set @CONFIRM_APPLY = 1 there only).
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

IF OBJECT_ID(N'pt.master_cost_rate', N'U') IS NULL
BEGIN
    SELECT N'pt.master_cost_rate missing — run local_dev_admin_edit_schema.sql' AS blocker;
    RETURN;
END;

PRINT N'=== PREVIEW — Live 96-combination grid (read-only) ===';

DECLARE @grid TABLE (
    delivery_side NVARCHAR(12) NOT NULL,
    category_snapshot NVARCHAR(128) NOT NULL,
    role_ref NVARCHAR(128) NOT NULL,
    experience_snapshot NVARCHAR(128) NOT NULL,
    synthetic_ref_cost DECIMAL(19, 6) NULL,
    prototype_mapping NVARCHAR(256) NOT NULL,
    PRIMARY KEY (delivery_side, category_snapshot, role_ref, experience_snapshot)
);

INSERT INTO @grid (delivery_side, category_snapshot, role_ref, experience_snapshot, synthetic_ref_cost, prototype_mapping)
VALUES
(N'Onshore', N'Analytics', N'Analyst', N'0-2 yrs', CAST(48 AS DECIMAL(19,6)), N'Analytics -> Analyst'),
(N'Onshore', N'Analytics', N'Analyst', N'3-5 yrs', CAST(60 AS DECIMAL(19,6)), N'Analytics -> Analyst'),
(N'Onshore', N'Analytics', N'Analyst', N'6-9 yrs', CAST(72 AS DECIMAL(19,6)), N'Analytics -> Analyst'),
(N'Onshore', N'Analytics', N'Analyst', N'10+ yrs', CAST(84 AS DECIMAL(19,6)), N'Analytics -> Analyst'),
(N'Onshore', N'Analytics', N'Senior Analyst', N'0-2 yrs', CAST(57 AS DECIMAL(19,6)), N'Analytics -> Senior Analyst'),
(N'Onshore', N'Analytics', N'Senior Analyst', N'3-5 yrs', CAST(69 AS DECIMAL(19,6)), N'Analytics -> Senior Analyst'),
(N'Onshore', N'Analytics', N'Senior Analyst', N'6-9 yrs', CAST(81 AS DECIMAL(19,6)), N'Analytics -> Senior Analyst'),
(N'Onshore', N'Analytics', N'Senior Analyst', N'10+ yrs', CAST(93 AS DECIMAL(19,6)), N'Analytics -> Senior Analyst'),
(N'Onshore', N'Analytics', N'Lead Analyst', N'0-2 yrs', CAST(66 AS DECIMAL(19,6)), N'Analytics -> Lead Analyst'),
(N'Onshore', N'Analytics', N'Lead Analyst', N'3-5 yrs', CAST(78 AS DECIMAL(19,6)), N'Analytics -> Lead Analyst'),
(N'Onshore', N'Analytics', N'Lead Analyst', N'6-9 yrs', CAST(90 AS DECIMAL(19,6)), N'Analytics -> Lead Analyst'),
(N'Onshore', N'Analytics', N'Lead Analyst', N'10+ yrs', CAST(102 AS DECIMAL(19,6)), N'Analytics -> Lead Analyst'),
(N'Onshore', N'Data Engineering', N'Analyst', N'0-2 yrs', CAST(50 AS DECIMAL(19,6)), N'Data Engineering -> Engineer'),
(N'Onshore', N'Data Engineering', N'Analyst', N'3-5 yrs', CAST(62 AS DECIMAL(19,6)), N'Data Engineering -> Engineer'),
(N'Onshore', N'Data Engineering', N'Analyst', N'6-9 yrs', CAST(74 AS DECIMAL(19,6)), N'Data Engineering -> Engineer'),
(N'Onshore', N'Data Engineering', N'Analyst', N'10+ yrs', CAST(86 AS DECIMAL(19,6)), N'Data Engineering -> Engineer'),
(N'Onshore', N'Data Engineering', N'Senior Analyst', N'0-2 yrs', CAST(59 AS DECIMAL(19,6)), N'Data Engineering -> Senior Engineer'),
(N'Onshore', N'Data Engineering', N'Senior Analyst', N'3-5 yrs', CAST(71 AS DECIMAL(19,6)), N'Data Engineering -> Senior Engineer'),
(N'Onshore', N'Data Engineering', N'Senior Analyst', N'6-9 yrs', CAST(83 AS DECIMAL(19,6)), N'Data Engineering -> Senior Engineer'),
(N'Onshore', N'Data Engineering', N'Senior Analyst', N'10+ yrs', CAST(95 AS DECIMAL(19,6)), N'Data Engineering -> Senior Engineer'),
(N'Onshore', N'Data Engineering', N'Lead Analyst', N'0-2 yrs', CAST(68 AS DECIMAL(19,6)), N'Data Engineering -> Architect'),
(N'Onshore', N'Data Engineering', N'Lead Analyst', N'3-5 yrs', CAST(80 AS DECIMAL(19,6)), N'Data Engineering -> Architect'),
(N'Onshore', N'Data Engineering', N'Lead Analyst', N'6-9 yrs', CAST(92 AS DECIMAL(19,6)), N'Data Engineering -> Architect'),
(N'Onshore', N'Data Engineering', N'Lead Analyst', N'10+ yrs', CAST(104 AS DECIMAL(19,6)), N'Data Engineering -> Architect'),
(N'Onshore', N'BI', N'Analyst', N'0-2 yrs', CAST(52 AS DECIMAL(19,6)), N'BI -> BI Developer'),
(N'Onshore', N'BI', N'Analyst', N'3-5 yrs', CAST(64 AS DECIMAL(19,6)), N'BI -> BI Developer'),
(N'Onshore', N'BI', N'Analyst', N'6-9 yrs', CAST(76 AS DECIMAL(19,6)), N'BI -> BI Developer'),
(N'Onshore', N'BI', N'Analyst', N'10+ yrs', CAST(88 AS DECIMAL(19,6)), N'BI -> BI Developer'),
(N'Onshore', N'BI', N'Senior Analyst', N'0-2 yrs', CAST(61 AS DECIMAL(19,6)), N'BI -> BI Lead'),
(N'Onshore', N'BI', N'Senior Analyst', N'3-5 yrs', CAST(73 AS DECIMAL(19,6)), N'BI -> BI Lead'),
(N'Onshore', N'BI', N'Senior Analyst', N'6-9 yrs', CAST(85 AS DECIMAL(19,6)), N'BI -> BI Lead'),
(N'Onshore', N'BI', N'Senior Analyst', N'10+ yrs', CAST(97 AS DECIMAL(19,6)), N'BI -> BI Lead'),
(N'Onshore', N'BI', N'Lead Analyst', N'0-2 yrs', NULL, N'MISSING'),
(N'Onshore', N'BI', N'Lead Analyst', N'3-5 yrs', NULL, N'MISSING'),
(N'Onshore', N'BI', N'Lead Analyst', N'6-9 yrs', NULL, N'MISSING'),
(N'Onshore', N'BI', N'Lead Analyst', N'10+ yrs', NULL, N'MISSING'),
(N'Onshore', N'AIML', N'Analyst', N'0-2 yrs', CAST(54 AS DECIMAL(19,6)), N'AI/ML -> ML Engineer'),
(N'Onshore', N'AIML', N'Analyst', N'3-5 yrs', CAST(66 AS DECIMAL(19,6)), N'AI/ML -> ML Engineer'),
(N'Onshore', N'AIML', N'Analyst', N'6-9 yrs', CAST(78 AS DECIMAL(19,6)), N'AI/ML -> ML Engineer'),
(N'Onshore', N'AIML', N'Analyst', N'10+ yrs', CAST(90 AS DECIMAL(19,6)), N'AI/ML -> ML Engineer'),
(N'Onshore', N'AIML', N'Senior Analyst', N'0-2 yrs', CAST(63 AS DECIMAL(19,6)), N'AI/ML -> Data Scientist'),
(N'Onshore', N'AIML', N'Senior Analyst', N'3-5 yrs', CAST(75 AS DECIMAL(19,6)), N'AI/ML -> Data Scientist'),
(N'Onshore', N'AIML', N'Senior Analyst', N'6-9 yrs', CAST(87 AS DECIMAL(19,6)), N'AI/ML -> Data Scientist'),
(N'Onshore', N'AIML', N'Senior Analyst', N'10+ yrs', CAST(99 AS DECIMAL(19,6)), N'AI/ML -> Data Scientist'),
(N'Onshore', N'AIML', N'Lead Analyst', N'0-2 yrs', CAST(72 AS DECIMAL(19,6)), N'AI/ML -> Principal'),
(N'Onshore', N'AIML', N'Lead Analyst', N'3-5 yrs', CAST(84 AS DECIMAL(19,6)), N'AI/ML -> Principal'),
(N'Onshore', N'AIML', N'Lead Analyst', N'6-9 yrs', CAST(96 AS DECIMAL(19,6)), N'AI/ML -> Principal'),
(N'Onshore', N'AIML', N'Lead Analyst', N'10+ yrs', CAST(108 AS DECIMAL(19,6)), N'AI/ML -> Principal'),
(N'Offshore', N'Analytics', N'Analyst', N'0-2 yrs', CAST(14 AS DECIMAL(19,6)), N'Analytics -> Analyst'),
(N'Offshore', N'Analytics', N'Analyst', N'3-5 yrs', CAST(18.5 AS DECIMAL(19,6)), N'Analytics -> Analyst'),
(N'Offshore', N'Analytics', N'Analyst', N'6-9 yrs', CAST(23 AS DECIMAL(19,6)), N'Analytics -> Analyst'),
(N'Offshore', N'Analytics', N'Analyst', N'10+ yrs', CAST(27.5 AS DECIMAL(19,6)), N'Analytics -> Analyst'),
(N'Offshore', N'Analytics', N'Senior Analyst', N'0-2 yrs', CAST(17.5 AS DECIMAL(19,6)), N'Analytics -> Senior Analyst'),
(N'Offshore', N'Analytics', N'Senior Analyst', N'3-5 yrs', CAST(22 AS DECIMAL(19,6)), N'Analytics -> Senior Analyst'),
(N'Offshore', N'Analytics', N'Senior Analyst', N'6-9 yrs', CAST(26.5 AS DECIMAL(19,6)), N'Analytics -> Senior Analyst'),
(N'Offshore', N'Analytics', N'Senior Analyst', N'10+ yrs', CAST(31 AS DECIMAL(19,6)), N'Analytics -> Senior Analyst'),
(N'Offshore', N'Analytics', N'Lead Analyst', N'0-2 yrs', CAST(21 AS DECIMAL(19,6)), N'Analytics -> Lead Analyst'),
(N'Offshore', N'Analytics', N'Lead Analyst', N'3-5 yrs', CAST(25.5 AS DECIMAL(19,6)), N'Analytics -> Lead Analyst'),
(N'Offshore', N'Analytics', N'Lead Analyst', N'6-9 yrs', CAST(30 AS DECIMAL(19,6)), N'Analytics -> Lead Analyst'),
(N'Offshore', N'Analytics', N'Lead Analyst', N'10+ yrs', CAST(34.5 AS DECIMAL(19,6)), N'Analytics -> Lead Analyst'),
(N'Offshore', N'Data Engineering', N'Analyst', N'0-2 yrs', CAST(14.5 AS DECIMAL(19,6)), N'Data Engineering -> Engineer'),
(N'Offshore', N'Data Engineering', N'Analyst', N'3-5 yrs', CAST(19 AS DECIMAL(19,6)), N'Data Engineering -> Engineer'),
(N'Offshore', N'Data Engineering', N'Analyst', N'6-9 yrs', CAST(23.5 AS DECIMAL(19,6)), N'Data Engineering -> Engineer'),
(N'Offshore', N'Data Engineering', N'Analyst', N'10+ yrs', CAST(28 AS DECIMAL(19,6)), N'Data Engineering -> Engineer'),
(N'Offshore', N'Data Engineering', N'Senior Analyst', N'0-2 yrs', CAST(18 AS DECIMAL(19,6)), N'Data Engineering -> Senior Engineer'),
(N'Offshore', N'Data Engineering', N'Senior Analyst', N'3-5 yrs', CAST(22.5 AS DECIMAL(19,6)), N'Data Engineering -> Senior Engineer'),
(N'Offshore', N'Data Engineering', N'Senior Analyst', N'6-9 yrs', CAST(27 AS DECIMAL(19,6)), N'Data Engineering -> Senior Engineer'),
(N'Offshore', N'Data Engineering', N'Senior Analyst', N'10+ yrs', CAST(31.5 AS DECIMAL(19,6)), N'Data Engineering -> Senior Engineer'),
(N'Offshore', N'Data Engineering', N'Lead Analyst', N'0-2 yrs', CAST(21.5 AS DECIMAL(19,6)), N'Data Engineering -> Architect'),
(N'Offshore', N'Data Engineering', N'Lead Analyst', N'3-5 yrs', CAST(26 AS DECIMAL(19,6)), N'Data Engineering -> Architect'),
(N'Offshore', N'Data Engineering', N'Lead Analyst', N'6-9 yrs', CAST(30.5 AS DECIMAL(19,6)), N'Data Engineering -> Architect'),
(N'Offshore', N'Data Engineering', N'Lead Analyst', N'10+ yrs', CAST(35 AS DECIMAL(19,6)), N'Data Engineering -> Architect'),
(N'Offshore', N'BI', N'Analyst', N'0-2 yrs', CAST(15 AS DECIMAL(19,6)), N'BI -> BI Developer'),
(N'Offshore', N'BI', N'Analyst', N'3-5 yrs', CAST(19.5 AS DECIMAL(19,6)), N'BI -> BI Developer'),
(N'Offshore', N'BI', N'Analyst', N'6-9 yrs', CAST(24 AS DECIMAL(19,6)), N'BI -> BI Developer'),
(N'Offshore', N'BI', N'Analyst', N'10+ yrs', CAST(28.5 AS DECIMAL(19,6)), N'BI -> BI Developer'),
(N'Offshore', N'BI', N'Senior Analyst', N'0-2 yrs', CAST(18.5 AS DECIMAL(19,6)), N'BI -> BI Lead'),
(N'Offshore', N'BI', N'Senior Analyst', N'3-5 yrs', CAST(23 AS DECIMAL(19,6)), N'BI -> BI Lead'),
(N'Offshore', N'BI', N'Senior Analyst', N'6-9 yrs', CAST(27.5 AS DECIMAL(19,6)), N'BI -> BI Lead'),
(N'Offshore', N'BI', N'Senior Analyst', N'10+ yrs', CAST(32 AS DECIMAL(19,6)), N'BI -> BI Lead'),
(N'Offshore', N'BI', N'Lead Analyst', N'0-2 yrs', NULL, N'MISSING'),
(N'Offshore', N'BI', N'Lead Analyst', N'3-5 yrs', NULL, N'MISSING'),
(N'Offshore', N'BI', N'Lead Analyst', N'6-9 yrs', NULL, N'MISSING'),
(N'Offshore', N'BI', N'Lead Analyst', N'10+ yrs', NULL, N'MISSING'),
(N'Offshore', N'AIML', N'Analyst', N'0-2 yrs', CAST(15.5 AS DECIMAL(19,6)), N'AI/ML -> ML Engineer'),
(N'Offshore', N'AIML', N'Analyst', N'3-5 yrs', CAST(20 AS DECIMAL(19,6)), N'AI/ML -> ML Engineer'),
(N'Offshore', N'AIML', N'Analyst', N'6-9 yrs', CAST(24.5 AS DECIMAL(19,6)), N'AI/ML -> ML Engineer'),
(N'Offshore', N'AIML', N'Analyst', N'10+ yrs', CAST(29 AS DECIMAL(19,6)), N'AI/ML -> ML Engineer'),
(N'Offshore', N'AIML', N'Senior Analyst', N'0-2 yrs', CAST(19 AS DECIMAL(19,6)), N'AI/ML -> Data Scientist'),
(N'Offshore', N'AIML', N'Senior Analyst', N'3-5 yrs', CAST(23.5 AS DECIMAL(19,6)), N'AI/ML -> Data Scientist'),
(N'Offshore', N'AIML', N'Senior Analyst', N'6-9 yrs', CAST(28 AS DECIMAL(19,6)), N'AI/ML -> Data Scientist'),
(N'Offshore', N'AIML', N'Senior Analyst', N'10+ yrs', CAST(32.5 AS DECIMAL(19,6)), N'AI/ML -> Data Scientist'),
(N'Offshore', N'AIML', N'Lead Analyst', N'0-2 yrs', CAST(22.5 AS DECIMAL(19,6)), N'AI/ML -> Principal'),
(N'Offshore', N'AIML', N'Lead Analyst', N'3-5 yrs', CAST(27 AS DECIMAL(19,6)), N'AI/ML -> Principal'),
(N'Offshore', N'AIML', N'Lead Analyst', N'6-9 yrs', CAST(31.5 AS DECIMAL(19,6)), N'AI/ML -> Principal'),
(N'Offshore', N'AIML', N'Lead Analyst', N'10+ yrs', NULL, N'AI/ML -> Principal');

SELECT COUNT_BIG(*) AS live_grid_rows FROM @grid;
SELECT delivery_side, COUNT_BIG(*) AS combination_count FROM @grid GROUP BY delivery_side ORDER BY delivery_side;

SELECT
    delivery_side,
    category_snapshot,
    role_ref,
    experience_snapshot,
    synthetic_ref_cost,
    prototype_mapping
FROM @grid
WHERE synthetic_ref_cost IS NULL
ORDER BY delivery_side, category_snapshot, role_ref, experience_snapshot;

DECLARE @proposed TABLE (
    delivery_side NVARCHAR(12) NOT NULL,
    category_snapshot NVARCHAR(128) NOT NULL,
    role_ref NVARCHAR(128) NOT NULL,
    experience_snapshot NVARCHAR(128) NOT NULL,
    cost_per_hour DECIMAL(19, 6) NOT NULL,
    PRIMARY KEY (delivery_side, category_snapshot, role_ref, experience_snapshot)
);

INSERT INTO @proposed (delivery_side, category_snapshot, role_ref, experience_snapshot, cost_per_hour)
VALUES
(N'Onshore', N'Analytics', N'Analyst', N'0-2 yrs', CAST(48 AS DECIMAL(19,6))),
(N'Onshore', N'Analytics', N'Analyst', N'3-5 yrs', CAST(60 AS DECIMAL(19,6))),
(N'Onshore', N'Analytics', N'Analyst', N'6-9 yrs', CAST(72 AS DECIMAL(19,6))),
(N'Onshore', N'Analytics', N'Analyst', N'10+ yrs', CAST(84 AS DECIMAL(19,6))),
(N'Onshore', N'Analytics', N'Senior Analyst', N'0-2 yrs', CAST(57 AS DECIMAL(19,6))),
(N'Onshore', N'Analytics', N'Senior Analyst', N'3-5 yrs', CAST(69 AS DECIMAL(19,6))),
(N'Onshore', N'Analytics', N'Senior Analyst', N'6-9 yrs', CAST(81 AS DECIMAL(19,6))),
(N'Onshore', N'Analytics', N'Senior Analyst', N'10+ yrs', CAST(93 AS DECIMAL(19,6))),
(N'Onshore', N'Analytics', N'Lead Analyst', N'0-2 yrs', CAST(66 AS DECIMAL(19,6))),
(N'Onshore', N'Analytics', N'Lead Analyst', N'3-5 yrs', CAST(78 AS DECIMAL(19,6))),
(N'Onshore', N'Analytics', N'Lead Analyst', N'6-9 yrs', CAST(90 AS DECIMAL(19,6))),
(N'Onshore', N'Analytics', N'Lead Analyst', N'10+ yrs', CAST(102 AS DECIMAL(19,6))),
(N'Onshore', N'Data Engineering', N'Analyst', N'0-2 yrs', CAST(50 AS DECIMAL(19,6))),
(N'Onshore', N'Data Engineering', N'Analyst', N'3-5 yrs', CAST(62 AS DECIMAL(19,6))),
(N'Onshore', N'Data Engineering', N'Analyst', N'6-9 yrs', CAST(74 AS DECIMAL(19,6))),
(N'Onshore', N'Data Engineering', N'Analyst', N'10+ yrs', CAST(86 AS DECIMAL(19,6))),
(N'Onshore', N'Data Engineering', N'Senior Analyst', N'0-2 yrs', CAST(59 AS DECIMAL(19,6))),
(N'Onshore', N'Data Engineering', N'Senior Analyst', N'3-5 yrs', CAST(71 AS DECIMAL(19,6))),
(N'Onshore', N'Data Engineering', N'Senior Analyst', N'6-9 yrs', CAST(83 AS DECIMAL(19,6))),
(N'Onshore', N'Data Engineering', N'Senior Analyst', N'10+ yrs', CAST(95 AS DECIMAL(19,6))),
(N'Onshore', N'Data Engineering', N'Lead Analyst', N'0-2 yrs', CAST(68 AS DECIMAL(19,6))),
(N'Onshore', N'Data Engineering', N'Lead Analyst', N'3-5 yrs', CAST(80 AS DECIMAL(19,6))),
(N'Onshore', N'Data Engineering', N'Lead Analyst', N'6-9 yrs', CAST(92 AS DECIMAL(19,6))),
(N'Onshore', N'Data Engineering', N'Lead Analyst', N'10+ yrs', CAST(104 AS DECIMAL(19,6))),
(N'Onshore', N'BI', N'Analyst', N'0-2 yrs', CAST(52 AS DECIMAL(19,6))),
(N'Onshore', N'BI', N'Analyst', N'3-5 yrs', CAST(64 AS DECIMAL(19,6))),
(N'Onshore', N'BI', N'Analyst', N'6-9 yrs', CAST(76 AS DECIMAL(19,6))),
(N'Onshore', N'BI', N'Analyst', N'10+ yrs', CAST(88 AS DECIMAL(19,6))),
(N'Onshore', N'BI', N'Senior Analyst', N'0-2 yrs', CAST(61 AS DECIMAL(19,6))),
(N'Onshore', N'BI', N'Senior Analyst', N'3-5 yrs', CAST(73 AS DECIMAL(19,6))),
(N'Onshore', N'BI', N'Senior Analyst', N'6-9 yrs', CAST(85 AS DECIMAL(19,6))),
(N'Onshore', N'BI', N'Senior Analyst', N'10+ yrs', CAST(97 AS DECIMAL(19,6))),
(N'Onshore', N'AIML', N'Analyst', N'0-2 yrs', CAST(54 AS DECIMAL(19,6))),
(N'Onshore', N'AIML', N'Analyst', N'3-5 yrs', CAST(66 AS DECIMAL(19,6))),
(N'Onshore', N'AIML', N'Analyst', N'6-9 yrs', CAST(78 AS DECIMAL(19,6))),
(N'Onshore', N'AIML', N'Analyst', N'10+ yrs', CAST(90 AS DECIMAL(19,6))),
(N'Onshore', N'AIML', N'Senior Analyst', N'0-2 yrs', CAST(63 AS DECIMAL(19,6))),
(N'Onshore', N'AIML', N'Senior Analyst', N'3-5 yrs', CAST(75 AS DECIMAL(19,6))),
(N'Onshore', N'AIML', N'Senior Analyst', N'6-9 yrs', CAST(87 AS DECIMAL(19,6))),
(N'Onshore', N'AIML', N'Senior Analyst', N'10+ yrs', CAST(99 AS DECIMAL(19,6))),
(N'Onshore', N'AIML', N'Lead Analyst', N'0-2 yrs', CAST(72 AS DECIMAL(19,6))),
(N'Onshore', N'AIML', N'Lead Analyst', N'3-5 yrs', CAST(84 AS DECIMAL(19,6))),
(N'Onshore', N'AIML', N'Lead Analyst', N'6-9 yrs', CAST(96 AS DECIMAL(19,6))),
(N'Onshore', N'AIML', N'Lead Analyst', N'10+ yrs', CAST(108 AS DECIMAL(19,6))),
(N'Offshore', N'Analytics', N'Analyst', N'0-2 yrs', CAST(14 AS DECIMAL(19,6))),
(N'Offshore', N'Analytics', N'Analyst', N'3-5 yrs', CAST(18.5 AS DECIMAL(19,6))),
(N'Offshore', N'Analytics', N'Analyst', N'6-9 yrs', CAST(23 AS DECIMAL(19,6))),
(N'Offshore', N'Analytics', N'Analyst', N'10+ yrs', CAST(27.5 AS DECIMAL(19,6))),
(N'Offshore', N'Analytics', N'Senior Analyst', N'0-2 yrs', CAST(17.5 AS DECIMAL(19,6))),
(N'Offshore', N'Analytics', N'Senior Analyst', N'3-5 yrs', CAST(22 AS DECIMAL(19,6))),
(N'Offshore', N'Analytics', N'Senior Analyst', N'6-9 yrs', CAST(26.5 AS DECIMAL(19,6))),
(N'Offshore', N'Analytics', N'Senior Analyst', N'10+ yrs', CAST(31 AS DECIMAL(19,6))),
(N'Offshore', N'Analytics', N'Lead Analyst', N'0-2 yrs', CAST(21 AS DECIMAL(19,6))),
(N'Offshore', N'Analytics', N'Lead Analyst', N'3-5 yrs', CAST(25.5 AS DECIMAL(19,6))),
(N'Offshore', N'Analytics', N'Lead Analyst', N'6-9 yrs', CAST(30 AS DECIMAL(19,6))),
(N'Offshore', N'Analytics', N'Lead Analyst', N'10+ yrs', CAST(34.5 AS DECIMAL(19,6))),
(N'Offshore', N'Data Engineering', N'Analyst', N'0-2 yrs', CAST(14.5 AS DECIMAL(19,6))),
(N'Offshore', N'Data Engineering', N'Analyst', N'3-5 yrs', CAST(19 AS DECIMAL(19,6))),
(N'Offshore', N'Data Engineering', N'Analyst', N'6-9 yrs', CAST(23.5 AS DECIMAL(19,6))),
(N'Offshore', N'Data Engineering', N'Analyst', N'10+ yrs', CAST(28 AS DECIMAL(19,6))),
(N'Offshore', N'Data Engineering', N'Senior Analyst', N'0-2 yrs', CAST(18 AS DECIMAL(19,6))),
(N'Offshore', N'Data Engineering', N'Senior Analyst', N'3-5 yrs', CAST(22.5 AS DECIMAL(19,6))),
(N'Offshore', N'Data Engineering', N'Senior Analyst', N'6-9 yrs', CAST(27 AS DECIMAL(19,6))),
(N'Offshore', N'Data Engineering', N'Senior Analyst', N'10+ yrs', CAST(31.5 AS DECIMAL(19,6))),
(N'Offshore', N'Data Engineering', N'Lead Analyst', N'0-2 yrs', CAST(21.5 AS DECIMAL(19,6))),
(N'Offshore', N'Data Engineering', N'Lead Analyst', N'3-5 yrs', CAST(26 AS DECIMAL(19,6))),
(N'Offshore', N'Data Engineering', N'Lead Analyst', N'6-9 yrs', CAST(30.5 AS DECIMAL(19,6))),
(N'Offshore', N'Data Engineering', N'Lead Analyst', N'10+ yrs', CAST(35 AS DECIMAL(19,6))),
(N'Offshore', N'BI', N'Analyst', N'0-2 yrs', CAST(15 AS DECIMAL(19,6))),
(N'Offshore', N'BI', N'Analyst', N'3-5 yrs', CAST(19.5 AS DECIMAL(19,6))),
(N'Offshore', N'BI', N'Analyst', N'6-9 yrs', CAST(24 AS DECIMAL(19,6))),
(N'Offshore', N'BI', N'Analyst', N'10+ yrs', CAST(28.5 AS DECIMAL(19,6))),
(N'Offshore', N'BI', N'Senior Analyst', N'0-2 yrs', CAST(18.5 AS DECIMAL(19,6))),
(N'Offshore', N'BI', N'Senior Analyst', N'3-5 yrs', CAST(23 AS DECIMAL(19,6))),
(N'Offshore', N'BI', N'Senior Analyst', N'6-9 yrs', CAST(27.5 AS DECIMAL(19,6))),
(N'Offshore', N'BI', N'Senior Analyst', N'10+ yrs', CAST(32 AS DECIMAL(19,6))),
(N'Offshore', N'AIML', N'Analyst', N'0-2 yrs', CAST(15.5 AS DECIMAL(19,6))),
(N'Offshore', N'AIML', N'Analyst', N'3-5 yrs', CAST(20 AS DECIMAL(19,6))),
(N'Offshore', N'AIML', N'Analyst', N'6-9 yrs', CAST(24.5 AS DECIMAL(19,6))),
(N'Offshore', N'AIML', N'Analyst', N'10+ yrs', CAST(29 AS DECIMAL(19,6))),
(N'Offshore', N'AIML', N'Senior Analyst', N'0-2 yrs', CAST(19 AS DECIMAL(19,6))),
(N'Offshore', N'AIML', N'Senior Analyst', N'3-5 yrs', CAST(23.5 AS DECIMAL(19,6))),
(N'Offshore', N'AIML', N'Senior Analyst', N'6-9 yrs', CAST(28 AS DECIMAL(19,6))),
(N'Offshore', N'AIML', N'Senior Analyst', N'10+ yrs', CAST(32.5 AS DECIMAL(19,6))),
(N'Offshore', N'AIML', N'Lead Analyst', N'0-2 yrs', CAST(22.5 AS DECIMAL(19,6))),
(N'Offshore', N'AIML', N'Lead Analyst', N'3-5 yrs', CAST(27 AS DECIMAL(19,6))),
(N'Offshore', N'AIML', N'Lead Analyst', N'6-9 yrs', CAST(31.5 AS DECIMAL(19,6)));

SELECT COUNT_BIG(*) AS proposed_insert_rows FROM @proposed;
SELECT COUNT_BIG(*) AS existing_master_rows FROM pt.master_cost_rate;

SELECT p.delivery_side, p.category_snapshot, p.role_ref, p.experience_snapshot, p.cost_per_hour
FROM @proposed AS p
WHERE EXISTS (
    SELECT 1 FROM pt.master_cost_rate AS m
    WHERE m.delivery_side = p.delivery_side
      AND m.category_snapshot = p.category_snapshot
      AND m.role_ref = p.role_ref
      AND m.experience_snapshot = p.experience_snapshot
)
ORDER BY p.delivery_side, p.category_snapshot;

SELECT p.delivery_side, p.category_snapshot, p.role_ref, p.experience_snapshot, p.cost_per_hour
FROM @proposed AS p
WHERE NOT EXISTS (
    SELECT 1 FROM pt.master_cost_rate AS m
    WHERE m.delivery_side = p.delivery_side
      AND m.category_snapshot = p.category_snapshot
      AND m.role_ref = p.role_ref
      AND m.experience_snapshot = p.experience_snapshot
)
ORDER BY p.delivery_side, p.category_snapshot;

SELECT
    N'Run local_dev_master_cost_rate_synthetic_apply.sql and set @CONFIRM_APPLY = 1 to persist rows' AS next_step;
