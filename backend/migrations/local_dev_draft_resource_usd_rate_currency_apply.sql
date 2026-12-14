/*
  local_dev_draft_resource_usd_rate_currency_apply.sql
  DATA FIX — PriceTrack_Dev only.

  Sets rate_currency = N'USD' for working-draft resources that:
    - belong to a USD currency_code working draft,
    - have effective cost and/or price rates,
    - have NULL rate_currency,
    - have NULL original rates and NULL rate_source_ref (manual $/hr entry; no master provenance).

  Does NOT set original_cost_rate, original_price_rate, rate_source_ref, or location_type.

  Run local_dev_draft_resource_usd_rate_currency_preview.sql first.
  Set @CONFIRM_APPLY = 1 to execute UPDATE inside an explicit transaction.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

DECLARE @CONFIRM_APPLY bit = 0; /* Change to 1 after preview approval */
DECLARE @UsdDraftCurrency nchar(3) = N'USD';

IF @CONFIRM_APPLY = 0
BEGIN
    SELECT
        N'SET @CONFIRM_APPLY = 1 to run UPDATE' AS instruction,
        COUNT_BIG(*) AS eligible_manual_usd_rate_rows
    FROM pt.draft_resource AS r
    INNER JOIN pt.working_draft AS wd ON wd.draft_id = r.draft_id
    WHERE r.rate_currency IS NULL
      AND (r.effective_cost_rate IS NOT NULL OR r.effective_price_rate IS NOT NULL)
      AND UPPER(LTRIM(RTRIM(ISNULL(wd.currency_code, N'USD')))) = @UsdDraftCurrency
      AND r.original_cost_rate IS NULL
      AND r.original_price_rate IS NULL
      AND r.rate_source_ref IS NULL;

    SELECT
        pc.opportunity_id,
        pc.case_display_id,
        r.draft_resource_id,
        r.role_ref,
        r.effective_cost_rate,
        r.effective_price_rate
    FROM pt.draft_resource AS r
    INNER JOIN pt.working_draft AS wd ON wd.draft_id = r.draft_id
    INNER JOIN pt.pricing_case AS pc ON pc.case_id = wd.case_id
    WHERE r.rate_currency IS NULL
      AND (r.effective_cost_rate IS NOT NULL OR r.effective_price_rate IS NOT NULL)
      AND UPPER(LTRIM(RTRIM(ISNULL(wd.currency_code, N'USD')))) = @UsdDraftCurrency
      AND r.original_cost_rate IS NULL
      AND r.original_price_rate IS NULL
      AND r.rate_source_ref IS NULL
    ORDER BY pc.opportunity_id, r.role_ref;

    RETURN;
END;

BEGIN TRY
    BEGIN TRANSACTION;

    UPDATE r
    SET rate_currency = @UsdDraftCurrency
    FROM pt.draft_resource AS r
    INNER JOIN pt.working_draft AS wd ON wd.draft_id = r.draft_id
    WHERE r.rate_currency IS NULL
      AND (r.effective_cost_rate IS NOT NULL OR r.effective_price_rate IS NOT NULL)
      AND UPPER(LTRIM(RTRIM(ISNULL(wd.currency_code, N'USD')))) = @UsdDraftCurrency
      AND r.original_cost_rate IS NULL
      AND r.original_price_rate IS NULL
      AND r.rate_source_ref IS NULL;

    DECLARE @updated bigint = @@ROWCOUNT;

    COMMIT TRANSACTION;

    SELECT @updated AS rows_updated, N'Committed' AS transaction_status;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0
        ROLLBACK TRANSACTION;

    SELECT
        ERROR_NUMBER() AS error_number,
        ERROR_MESSAGE() AS error_message,
        N'Rolled back' AS transaction_status;
    THROW;
END CATCH;

GO