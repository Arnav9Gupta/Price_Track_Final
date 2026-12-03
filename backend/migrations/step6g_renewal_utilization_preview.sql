-- PREVIEW ONLY — optional pt.pricing_case utilization + contract end columns (PriceTrack_Dev)
SET NOCOUNT ON;
DECLARE @CONFIRM_APPLY bit = 0;
IF @CONFIRM_APPLY <> 0 RAISERROR(N'Preview script is read-only', 16, 1);

SELECT N'pt.pricing_case' AS table_name,
       COL_LENGTH(N'pt.pricing_case', N'prior_sow_weekly_hours') AS prior_sow_weekly_hours,
       COL_LENGTH(N'pt.pricing_case', N'actual_weekly_hours') AS actual_weekly_hours,
       COL_LENGTH(N'pt.pricing_case', N'contract_end_date') AS contract_end_date;

PRINT N'Apply step6g_renewal_utilization_apply.sql when columns are missing.';
PRINT N'Data source mapping: prior_sow_weekly_hours ← Project Track prior SOW; actual_weekly_hours ← resource system; contract_end_date ← Salesforce contract end (not close date).';