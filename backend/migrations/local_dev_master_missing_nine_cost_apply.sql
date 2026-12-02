/*
  APPLY missing nine reference costs — set @CONFIRM_APPLY = 1 after reviewing preview.
  Inserts only; never updates existing cost_per_hour or price_per_hour values.
  Nine combinations match local_dev_master_missing_nine_cost_preview.sql exactly.
*/
SET NOCOUNT ON;
DECLARE @CONFIRM_APPLY bit = 0;

IF DB_NAME() <> N'PriceTrack_Dev' THROW 60000, N'PriceTrack_Dev only.', 1;
IF OBJECT_ID(N'pt.master_cost_rate', N'U') IS NULL THROW 60001, N'pt.master_cost_rate missing.', 1;
IF COL_LENGTH(N'pt.master_cost_rate', N'cost_per_hour') IS NULL THROW 60002, N'cost_per_hour column missing.', 1;

SELECT @CONFIRM_APPLY AS confirm_apply_flag;
IF @CONFIRM_APPLY = 0
BEGIN
    SELECT N'No changes' AS transaction_status;
    RETURN;
END;

DECLARE @rows_before bigint;
DECLARE @rows_after bigint;
DECLARE @rows_inserted bigint = 0;

SELECT @rows_before = COUNT_BIG(*) FROM pt.master_cost_rate;

BEGIN TRY
    BEGIN TRANSACTION;
    ;WITH seed AS (
        SELECT
            v.delivery_side,
            v.category_snapshot,
            v.role_ref,
            v.experience_snapshot,
            derived.proposed_cost
        FROM (VALUES
            (N'Onshore', N'BI', N'Lead Analyst', N'0-2 yrs'),
            (N'Onshore', N'BI', N'Lead Analyst', N'3-5 yrs'),
            (N'Onshore', N'BI', N'Lead Analyst', N'6-9 yrs'),
            (N'Onshore', N'BI', N'Lead Analyst', N'10+ yrs'),
            (N'Offshore', N'BI', N'Lead Analyst', N'0-2 yrs'),
            (N'Offshore', N'BI', N'Lead Analyst', N'3-5 yrs'),
            (N'Offshore', N'BI', N'Lead Analyst', N'6-9 yrs'),
            (N'Offshore', N'BI', N'Lead Analyst', N'10+ yrs'),
            (N'Offshore', N'AIML', N'Lead Analyst', N'10+ yrs')
        ) AS v(delivery_side, category_snapshot, role_ref, experience_snapshot)
        CROSS APPLY (
            SELECT CASE
                WHEN v.category_snapshot = N'BI' THEN (
                    SELECT TOP (1) ROUND(m.cost_per_hour * CAST(1.15 AS DECIMAL(19, 6)), 2)
                    FROM pt.master_cost_rate AS m
                    WHERE m.delivery_side = v.delivery_side
                      AND m.category_snapshot = N'BI'
                      AND m.role_ref = N'Senior Analyst'
                      AND m.experience_snapshot = v.experience_snapshot
                )
                WHEN v.delivery_side = N'Offshore' AND v.category_snapshot = N'AIML' THEN (
                    SELECT TOP (1) ROUND(m.cost_per_hour * CAST(1.10 AS DECIMAL(19, 6)), 2)
                    FROM pt.master_cost_rate AS m
                    WHERE m.delivery_side = N'Offshore'
                      AND m.category_snapshot = N'AIML'
                      AND m.role_ref = N'Lead Analyst'
                      AND m.experience_snapshot = N'6-9 yrs'
                )
                ELSE NULL
            END AS proposed_cost
        ) AS derived
    )
    INSERT INTO pt.master_cost_rate (delivery_side, category_snapshot, role_ref, experience_snapshot, cost_per_hour)
    SELECT
        s.delivery_side,
        s.category_snapshot,
        s.role_ref,
        s.experience_snapshot,
        s.proposed_cost
    FROM seed AS s
    WHERE s.proposed_cost IS NOT NULL
      AND NOT EXISTS (
          SELECT 1
          FROM pt.master_cost_rate AS m
          WHERE m.delivery_side = s.delivery_side
            AND m.category_snapshot = s.category_snapshot
            AND m.role_ref = s.role_ref
            AND m.experience_snapshot = s.experience_snapshot
      );

    SET @rows_inserted = @@ROWCOUNT;
    SELECT @rows_after = COUNT_BIG(*) FROM pt.master_cost_rate;

    IF @rows_before + @rows_inserted <> @rows_after
        THROW 60003, N'Master row count inconsistent after insert — rolled back.', 1;

    COMMIT TRANSACTION;

    SELECT
        N'Committed' AS transaction_status,
        @rows_before AS master_rows_before,
        @rows_inserted AS rows_inserted,
        @rows_after AS master_rows_after;

    SELECT
        SUM(CASE WHEN m.delivery_side = N'Onshore' THEN 1 ELSE 0 END) AS onshore_combinations,
        SUM(CASE WHEN m.delivery_side = N'Offshore' THEN 1 ELSE 0 END) AS offshore_combinations,
        SUM(CASE WHEN m.cost_per_hour IS NOT NULL THEN 1 ELSE 0 END) AS rows_with_cost,
        SUM(CASE WHEN m.price_per_hour IS NOT NULL THEN 1 ELSE 0 END) AS rows_with_price
    FROM pt.master_cost_rate AS m;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;