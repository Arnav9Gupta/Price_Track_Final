/*
  local_dev_pricing_admin_read_grant.sql
  Optional — grants pricing:admin:read to active dbo.user_roles.role = admin on PriceTrack_Dev.

  Run only after local_dev_administration_inspection.sql confirms Asha Verma holds admin role.
  Idempotent; does not modify passwords or case assignments.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59900, N'This script must run on PriceTrack_Dev only.', 1;

BEGIN TRY
    BEGIN TRANSACTION;

    IF NOT EXISTS (SELECT 1 FROM dbo.access_permission WHERE permission_key = N'pricing:admin:read')
    BEGIN
        INSERT INTO dbo.access_permission (
            permission_key, area, label, description, kind, is_sensitive, sort_order, created_at
        )
        VALUES (
            N'pricing:admin:read',
            N'pricing',
            N'Administration workspace',
            N'Read workspace settings sections',
            N'org',
            0,
            90,
            SYSUTCDATETIME()
        );
    END;

    INSERT INTO dbo.access_role_permission (role_key, permission_key, created_at)
    SELECT N'admin', N'pricing:admin:read', SYSUTCDATETIME()
    WHERE EXISTS (SELECT 1 FROM dbo.access_role WHERE role_key = N'admin' AND is_active = 1)
      AND NOT EXISTS (
          SELECT 1 FROM dbo.access_role_permission
          WHERE role_key = N'admin' AND permission_key = N'pricing:admin:read'
      );

    COMMIT TRANSACTION;
    SELECT N'Committed' AS status;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;

PRINT '=== Verify admin role grant ===';
SELECT u.email, ur.role, rp.permission_key
FROM dbo.auth_users AS u
INNER JOIN dbo.user_roles AS ur ON ur.user_id = u.id AND ur.is_active = 1
LEFT JOIN dbo.access_role_permission AS rp
    ON rp.role_key = ur.role AND rp.permission_key = N'pricing:admin:read'
WHERE LOWER(u.email) = N'asha.verma@example.com';