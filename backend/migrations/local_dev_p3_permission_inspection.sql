/*
  local_dev_p3_permission_inspection.sql
  READ-ONLY — effective principal and permission boundaries for P3 recovery.

  Controlled entry: EXECUTE on pt.sp_abandon_unsubmitted_provisional_capture only.
  SESSION_CONTEXT is not an independent authorization boundary.

  Do not GRANT/REVOKE from this script.
*/
SET NOCOUNT ON;

IF DB_NAME() NOT IN (N'PriceTrack_Dev', N'PriceTrack_P3_Integration_Test')
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

SELECT N'=== CURRENT SESSION PRINCIPAL ===' AS section;

SELECT
    SUSER_SNAME() AS login_name,
    USER_NAME() AS database_user_name,
    ORIGINAL_LOGIN() AS original_login,
    IS_MEMBER(N'db_owner') AS is_db_owner,
    IS_SRVROLEMEMBER(N'sysadmin') AS is_sysadmin;

SELECT N'=== EFFECTIVE PERMISSIONS (HAS_PERMS_BY_NAME) ===' AS section;

SELECT
    N'pt.sp_abandon_unsubmitted_provisional_capture' AS object_name,
    HAS_PERMS_BY_NAME(N'pt.sp_abandon_unsubmitted_provisional_capture', N'OBJECT', N'EXECUTE') AS effective_execute,
    HAS_PERMS_BY_NAME(N'pt.pricing_version', N'OBJECT', N'DELETE') AS effective_delete_pricing_version,
    HAS_PERMS_BY_NAME(N'pt.version_provisional_result', N'OBJECT', N'DELETE') AS effective_delete_provisional_result;

SELECT N'=== DATABASE ROLES FOR CURRENT USER ===' AS section;

SELECT dp.name AS database_role
FROM sys.database_role_members AS drm
INNER JOIN sys.database_principals AS dp ON dp.principal_id = drm.role_principal_id
INNER JOIN sys.database_principals AS mp ON mp.principal_id = drm.member_principal_id
WHERE mp.name = USER_NAME();

SELECT N'=== EXPLICIT PERMISSIONS ON P3 RECOVERY PROCEDURE ===' AS section;

SELECT
    perm.class_desc,
    OBJECT_SCHEMA_NAME(perm.major_id) AS schema_name,
    OBJECT_NAME(perm.major_id) AS object_name,
    dp.name AS grantee,
    perm.permission_name,
    perm.state_desc
FROM sys.database_permissions AS perm
INNER JOIN sys.database_principals AS dp ON dp.principal_id = perm.grantee_principal_id
WHERE perm.major_id = OBJECT_ID(N'pt.sp_abandon_unsubmitted_provisional_capture', N'P')
ORDER BY grantee, permission_name, state_desc;

IF OBJECT_ID(N'pt.sp_abandon_unsubmitted_provisional_capture', N'P') IS NULL
    SELECT N'NOTE' AS note, N'Procedure not deployed — explicit permission section empty.' AS detail;

SELECT N'=== EXPLICIT TABLE DELETE PERMISSIONS (version family) ===' AS section;

SELECT
    OBJECT_SCHEMA_NAME(perm.major_id) AS schema_name,
    OBJECT_NAME(perm.major_id) AS table_name,
    dp.name AS grantee,
    perm.permission_name,
    perm.state_desc,
    CASE
        WHEN dp.name = USER_NAME() AND IS_MEMBER(N'db_owner') = 1 THEN N'inherited_via_db_owner'
        WHEN perm.state_desc = N'GRANT' THEN N'explicit'
        ELSE perm.state_desc
    END AS permission_source_hint
FROM sys.database_permissions AS perm
INNER JOIN sys.database_principals AS dp ON dp.principal_id = perm.grantee_principal_id
WHERE perm.permission_name = N'DELETE'
  AND perm.major_id IN (
      OBJECT_ID(N'pt.pricing_version'),
      OBJECT_ID(N'pt.version_provisional_result'),
      OBJECT_ID(N'pt.version_resource'),
      OBJECT_ID(N'pt.version_additional_cost'),
      OBJECT_ID(N'pt.version_cola')
  )
ORDER BY table_name, grantee;

SELECT N'=== MANUAL GRANT EXAMPLE (not executed) ===' AS section;

SELECT N'
GRANT EXECUTE ON pt.sp_abandon_unsubmitted_provisional_capture TO [YourAppLogin];
-- Do NOT grant DELETE on version tables to the application login.
' AS manual_grant_example;