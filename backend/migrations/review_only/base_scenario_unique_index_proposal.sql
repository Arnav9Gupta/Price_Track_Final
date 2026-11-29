-- REVIEW ONLY — do not execute from MSI.
-- Enforces at most one active Base Scenario per Pricing Case (SQL Server filtered unique index).
IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = N'UX_pricing_scenario_one_base_per_case'
      AND object_id = OBJECT_ID(N'pt.pricing_scenario')
)
BEGIN
    CREATE UNIQUE INDEX UX_pricing_scenario_one_base_per_case
    ON pt.pricing_scenario (case_id)
    WHERE scenario_kind = N'Base' AND deleted_at IS NULL;
END;