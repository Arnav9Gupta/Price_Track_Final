/*
  local_dev_nine_personas_case_access.sql
  Target: PriceTrack_Dev only — grants pricing:case:read to roles held by the nine @example.com personas.
  Does NOT create users, roles, passwords, or pricing:case:write grants.
  Idempotent: safe to re-run.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    THROW 59001, N'This script must run on database PriceTrack_Dev only.', 1;
END;

IF OBJECT_ID(N'dbo.access_permission', N'U') IS NULL
    THROW 59002, N'Missing dbo.access_permission', 1;
IF OBJECT_ID(N'dbo.access_role', N'U') IS NULL
    THROW 59003, N'Missing dbo.access_role', 1;
IF OBJECT_ID(N'dbo.access_role_permission', N'U') IS NULL
    THROW 59004, N'Missing dbo.access_role_permission', 1;
IF OBJECT_ID(N'dbo.user_roles', N'U') IS NULL
    THROW 59005, N'Missing dbo.user_roles', 1;
IF OBJECT_ID(N'dbo.auth_users', N'U') IS NULL
    THROW 59006, N'Missing dbo.auth_users', 1;

DECLARE @perm NVARCHAR(96) = N'pricing:case:read';

BEGIN TRY
    BEGIN TRANSACTION;

    IF NOT EXISTS (SELECT 1 FROM dbo.access_permission WHERE permission_key = @perm)
    BEGIN
        INSERT INTO dbo.access_permission (
            permission_key, area, label, description, kind, is_sensitive, sort_order, created_at
        )
        VALUES (
            @perm,
            N'pricing',
            N'Read pricing case',
            N'Read case workspace (development personas)',
            N'scoped',
            0,
            10,
            SYSUTCDATETIME()
        );
    END;

    DECLARE @emails TABLE (email NVARCHAR(320) NOT NULL PRIMARY KEY);
    INSERT INTO @emails (email) VALUES
        (N'aarav.rao@example.com'),
        (N'priya.menon@example.com'),
        (N'neha.kapoor@example.com'),
        (N'evp@example.com'),
        (N'ceo@example.com'),
        (N'sales.lead@example.com'),
        (N'hr.spoc1@example.com'),
        (N'hr.spoc2@example.com'),
        (N'asha.verma@example.com');

    DECLARE @missing_users INT;
    SELECT @missing_users = COUNT(*)
    FROM @emails AS e
    WHERE NOT EXISTS (
        SELECT 1 FROM dbo.auth_users AS u
        WHERE LOWER(u.email) = LOWER(e.email) AND u.status = N'active'
    );
    IF @missing_users > 0
        THROW 59007, N'One or more development persona accounts are missing or inactive in dbo.auth_users.', 1;

    INSERT INTO dbo.access_role_permission (role_key, permission_key, created_at)
    SELECT DISTINCT ur.role, @perm, SYSUTCDATETIME()
    FROM @emails AS e
    INNER JOIN dbo.auth_users AS u ON LOWER(u.email) = LOWER(e.email) AND u.status = N'active'
    INNER JOIN dbo.user_roles AS ur ON ur.user_id = u.id AND ur.is_active = 1
    INNER JOIN dbo.access_role AS ar ON ar.role_key = ur.role AND ar.is_active = 1
    WHERE NOT EXISTS (
        SELECT 1
        FROM dbo.access_role_permission AS rp
        WHERE rp.role_key = ur.role AND rp.permission_key = @perm
    );

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;

PRINT N'--- Verification: personas, roles, pricing:case:read grant ---';

SELECT
    u.email,
    u.display_name,
    ur.role,
    CASE WHEN rp.permission_key IS NOT NULL THEN N'yes' ELSE N'no' END AS has_pricing_case_read
FROM @emails AS e
INNER JOIN dbo.auth_users AS u ON LOWER(u.email) = LOWER(e.email)
LEFT JOIN dbo.user_roles AS ur ON ur.user_id = u.id AND ur.is_active = 1
LEFT JOIN dbo.access_role_permission AS rp
    ON rp.role_key = ur.role AND rp.permission_key = @perm
ORDER BY u.email, ur.role;

SELECT
    u.email,
    CASE WHEN EXISTS (
        SELECT 1
        FROM dbo.user_roles ur
        INNER JOIN dbo.access_role_permission rp ON rp.role_key = ur.role AND rp.permission_key = @perm
        WHERE ur.user_id = u.id AND ur.is_active = 1
    ) THEN N'OK' ELSE N'MISSING READ' END AS case_read_status
FROM @emails AS e
INNER JOIN dbo.auth_users AS u ON LOWER(u.email) = LOWER(e.email)
ORDER BY u.email;