/*
  local_dev_master_cost_rate_verify_readonly.sql
  READ-ONLY post-apply verification for pt.master_cost_rate (PriceTrack_Dev).
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

SELECT COUNT(*) AS master_row_count FROM pt.master_cost_rate;

SELECT COUNT(*) AS duplicate_lookup_keys
FROM (
    SELECT delivery_side, category_snapshot, role_ref, experience_snapshot, COUNT(*) AS c
    FROM pt.master_cost_rate
    GROUP BY delivery_side, category_snapshot, role_ref, experience_snapshot
    HAVING COUNT(*) > 1
) d;

SELECT COUNT(*) AS invalid_zero_or_null_cost
FROM pt.master_cost_rate
WHERE cost_per_hour IS NULL OR cost_per_hour <= 0;