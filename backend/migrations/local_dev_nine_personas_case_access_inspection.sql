/* Read-only inspection — run before local_dev_nine_personas_case_access.sql if schema is uncertain. */
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
END;

SELECT TABLE_SCHEMA, TABLE_NAME
FROM INFORMATION_SCHEMA.TABLES
WHERE TABLE_NAME IN (
    N'access_permission',
    N'access_role',
    N'access_role_permission',
    N'user_roles',
    N'auth_users',
    N'auth_password_credentials'
)
ORDER BY TABLE_NAME;

SELECT
    u.email,
    u.status,
    ur.role,
    ur.is_active AS role_active,
    CASE WHEN w.permission_key IS NOT NULL THEN N'yes' ELSE N'no' END AS has_case_write,
    CASE WHEN r.permission_key IS NOT NULL THEN N'yes' ELSE N'no' END AS has_case_read
FROM dbo.auth_users AS u
LEFT JOIN dbo.user_roles AS ur ON ur.user_id = u.id
LEFT JOIN dbo.access_role_permission AS w ON w.role_key = ur.role AND w.permission_key = N'pricing:case:write'
LEFT JOIN dbo.access_role_permission AS r ON r.role_key = ur.role AND r.permission_key = N'pricing:case:read'
WHERE u.email LIKE N'%@example.com'
ORDER BY u.email, ur.role;