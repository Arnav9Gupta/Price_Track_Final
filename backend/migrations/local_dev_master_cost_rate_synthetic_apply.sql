/*
  local_dev_master_cost_rate_synthetic_apply.sql
  STANDALONE APPLY — does not depend on preview script session state.

  Set @CONFIRM_APPLY = 1 below to insert 87 synthetic rates (idempotent).
  87 = 44 Onshore + 43 Offshore expected on first successful apply.
  Analytics: Live roles match prototype Analytics roles.
  Data Engineering: Analyst→Engineer, Senior Analyst→Senior Engineer, Lead Analyst→Architect.
  BI: Analyst→BI Developer, Senior Analyst→BI Lead; Lead Analyst has no prototype role (MISSING).
  AIML: Analyst→ML Engineer, Senior Analyst→Data Scientist, Lead Analyst→Principal (category AI/ML in prototype).
  Experience: Live hyphen labels map to prototype en-dash (0-2 yrs → 0–2 yrs).
  Known prototype gap: Offshore AI/ML Principal 10+ yrs (affects Live AIML Lead Analyst 10+ yrs offshore).
*/
SET NOCOUNT ON;

/* ========== CHANGE THIS FLAG IN THIS FILE ONLY ========== */
DECLARE @CONFIRM_APPLY bit = 0;
/* ======================================================== */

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

PRINT N'=== APPLY — synthetic master cost rates ===';
SELECT @CONFIRM_APPLY AS confirm_apply_flag;
SELECT CASE WHEN @CONFIRM_APPLY = 1 THEN N'APPLY branch will run' ELSE N'APPLY skipped — set @CONFIRM_APPLY = 1 in this file' END AS apply_status;

SELECT COUNT_BIG(*) AS total_master_rates_before FROM pt.master_cost_rate;
SELECT delivery_side, COUNT_BIG(*) AS cnt_before
FROM pt.master_cost_rate
GROUP BY delivery_side
ORDER BY delivery_side;

IF @CONFIRM_APPLY = 0
BEGIN
    SELECT
        N'No changes made' AS transaction_status,
        0 AS rows_inserted,
        (SELECT COUNT_BIG(*) FROM pt.master_cost_rate) AS total_master_rates_after;
    RETURN;
END;

DECLARE @rows_inserted bigint = 0;

BEGIN TRY
    BEGIN TRANSACTION;

    INSERT INTO pt.master_cost_rate (delivery_side, category_snapshot, role_ref, experience_snapshot, cost_per_hour)
    SELECT
        v.delivery_side,
        v.category_snapshot,
        v.role_ref,
        v.experience_snapshot,
        v.cost_per_hour
    FROM (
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
(N'Offshore', N'AIML', N'Lead Analyst', N'6-9 yrs', CAST(31.5 AS DECIMAL(19,6)))
    ) AS v(delivery_side, category_snapshot, role_ref, experience_snapshot, cost_per_hour)
    WHERE NOT EXISTS (
        SELECT 1
        FROM pt.master_cost_rate AS m
        WHERE m.delivery_side = v.delivery_side
          AND m.category_snapshot = v.category_snapshot
          AND m.role_ref = v.role_ref
          AND m.experience_snapshot = v.experience_snapshot
    );

    SET @rows_inserted = @@ROWCOUNT;

    COMMIT TRANSACTION;

    SELECT
        @rows_inserted AS rows_inserted,
        N'Committed' AS transaction_status;

    SELECT COUNT_BIG(*) AS total_master_rates_after FROM pt.master_cost_rate;
    SELECT delivery_side, COUNT_BIG(*) AS combination_count
    FROM pt.master_cost_rate
    GROUP BY delivery_side
    ORDER BY delivery_side;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    SELECT
        ERROR_NUMBER() AS error_number,
        ERROR_MESSAGE() AS error_message,
        N'Rolled back' AS transaction_status,
        @rows_inserted AS rows_inserted;
    THROW;
END CATCH;
