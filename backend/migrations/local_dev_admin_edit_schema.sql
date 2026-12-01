/*
  local_dev_admin_edit_schema.sql — PriceTrack_Dev only (manual SSMS).

  Creates objects required for administration edits when missing:
    - dbo.access_permission pricing:financial:view
    - dbo.access_role financial_view + grant
    - pt.master_cost_rate (Onshore/Offshore hourly master)

  DOES NOT create or alter pt.cola_rule — that table already exists in PriceTrack_Dev
  with effective-dated columns (region_ref, rule_version, configured_by, etc.).

  COLA seeding: run local_dev_admin_master_cola_seed.sql for read-only diagnostics only.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 60000, N'This script must run on PriceTrack_Dev only.', 1;

BEGIN TRY
    BEGIN TRANSACTION;

    IF NOT EXISTS (SELECT 1 FROM dbo.access_permission WHERE permission_key = N'pricing:financial:view')
    BEGIN
        INSERT INTO dbo.access_permission (
            permission_key, area, label, description, kind, is_sensitive, sort_order, created_at
        )
        VALUES (
            N'pricing:financial:view',
            N'pricing',
            N'View financial costs',
            N'View cost rates and financial summaries (independent of job title)',
            N'org',
            1,
            25,
            SYSUTCDATETIME()
        );
    END;

    IF NOT EXISTS (SELECT 1 FROM dbo.access_role WHERE role_key = N'financial_view')
    BEGIN
        INSERT INTO dbo.access_role (
            role_key, name, description, is_system, is_active, created_at
        )
        VALUES (
            N'financial_view',
            N'Financial view (supplemental)',
            N'Supplemental grant for pricing:financial:view — not a job title',
            0,
            1,
            SYSUTCDATETIME()
        );
    END;

    IF NOT EXISTS (
        SELECT 1 FROM dbo.access_role_permission
        WHERE role_key = N'financial_view' AND permission_key = N'pricing:financial:view'
    )
    BEGIN
        INSERT INTO dbo.access_role_permission (role_key, permission_key, created_at)
        VALUES (N'financial_view', N'pricing:financial:view', SYSUTCDATETIME());
    END;

    IF OBJECT_ID(N'pt.master_cost_rate', N'U') IS NULL
    BEGIN
        CREATE TABLE pt.master_cost_rate (
            master_cost_rate_id UNIQUEIDENTIFIER NOT NULL
                CONSTRAINT DF_master_cost_rate_id DEFAULT (NEWSEQUENTIALID()),
            delivery_side NVARCHAR(12) NOT NULL,
            category_snapshot NVARCHAR(128) NOT NULL,
            role_ref NVARCHAR(128) NOT NULL,
            experience_snapshot NVARCHAR(128) NOT NULL,
            cost_per_hour DECIMAL(19, 6) NULL,
            updated_at DATETIME2(3) NOT NULL
                CONSTRAINT DF_master_cost_rate_updated DEFAULT (SYSUTCDATETIME()),
            updated_by UNIQUEIDENTIFIER NULL,
            CONSTRAINT PK_master_cost_rate PRIMARY KEY (master_cost_rate_id),
            CONSTRAINT CK_master_cost_rate_side CHECK (delivery_side IN (N'Onshore', N'Offshore')),
            CONSTRAINT UQ_master_cost_rate_keys UNIQUE (
                delivery_side, category_snapshot, role_ref, experience_snapshot
            )
        );
    END;

    COMMIT TRANSACTION;
    SELECT N'Schema committed' AS status;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;

PRINT N'=== Verification ===';
SELECT permission_key FROM dbo.access_permission WHERE permission_key = N'pricing:financial:view';
SELECT COL_LENGTH(N'pt.master_cost_rate', N'delivery_side') AS master_cost_rate_ok;
SELECT COL_LENGTH(N'pt.cola_rule', N'region_ref') AS cola_rule_region_ref_ok;
SELECT COL_LENGTH(N'pt.cola_rule', N'rule_version') AS cola_rule_version_ok;
IF COL_LENGTH(N'pt.cola_rule', N'region_key') IS NOT NULL
    SELECT N'WARNING: region_key exists — not the authoritative COLA schema' AS cola_schema_note;