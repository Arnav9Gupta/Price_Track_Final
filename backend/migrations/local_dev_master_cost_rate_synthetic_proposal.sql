/*
  local_dev_master_cost_rate_synthetic_proposal.sql
  DISABLED BY DEFAULT — do not run without explicit approval.

  Synthetic hourly costs derived from frontend prototype lookup formula only
  (NOT confidential company rates). All values are development placeholders.

  Default @CONFIRM_APPLY = 0 — preview only.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

SELECT N'Synthetic master cost seed is DISABLED. Set @CONFIRM_APPLY = 1 only after business approval.' AS status;
SELECT COUNT_BIG(*) AS existing_master_rows FROM pt.master_cost_rate;

DECLARE @CONFIRM_APPLY bit = 0;
IF @CONFIRM_APPLY = 0
    RETURN;

/* No INSERT implemented: populate via Administration Pricing Master or approved seed spec. */