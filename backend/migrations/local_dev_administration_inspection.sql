/*
  local_dev_administration_inspection.sql
  Read-only — PriceTrack_Dev + catalog discovery for Administration workspace.

  Run in SSMS 22 before enabling pricing:admin:read grants or rate-master configuration.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
END;

PRINT '=== Auth users (@example.com) ===';
SELECT u.id, u.display_name, u.email, u.status
FROM dbo.auth_users AS u
WHERE LOWER(u.email) LIKE N'%@example.com'
ORDER BY u.display_name;

PRINT '=== Active roles ===';
SELECT u.email, ur.role, ur.is_active
FROM dbo.auth_users AS u
INNER JOIN dbo.user_roles AS ur ON ur.user_id = u.id
WHERE LOWER(u.email) LIKE N'%@example.com'
ORDER BY u.email, ur.role;

PRINT '=== pricing:admin:read and financial permission keys ===';
SELECT permission_key, area, label, is_sensitive
FROM dbo.access_permission
WHERE permission_key IN (N'pricing:admin:read')
   OR permission_key LIKE N'pricing:%financial%'
   OR permission_key LIKE N'pricing:%cost%'
   OR (area = N'pricing' AND is_sensitive = 1)
ORDER BY permission_key;

PRINT '=== Case assignments (display id + roles) ===';
SELECT
    pc.case_display_id,
    pc.proposal_number,
    ca.assignment_role,
    u.display_name
FROM pt.pricing_case AS pc
LEFT JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id
LEFT JOIN dbo.auth_users AS u ON u.id = ca.user_id
ORDER BY pc.case_display_id, pc.proposal_number, ca.assignment_role;

PRINT '=== Candidate master-rate tables in pt schema ===';
SELECT t.name AS table_name
FROM sys.tables AS t
WHERE t.schema_id = SCHEMA_ID(N'pt')
  AND (
      t.name LIKE N'%master%'
      OR t.name LIKE N'%rate%'
      OR t.name LIKE N'%cola%'
  )
ORDER BY t.name;

PRINT '=== Governance versions ===';
IF OBJECT_ID(N'pt.governance_version', N'U') IS NOT NULL
    SELECT governance_version_id, version_number, effective_from, effective_to
    FROM pt.governance_version
    ORDER BY version_number;
ELSE
    SELECT N'pt.governance_version missing' AS note;

PRINT '=== Recent case_event rows ===';
IF OBJECT_ID(N'pt.case_event', N'U') IS NOT NULL
    SELECT TOP (20) occurred_at, event_type, case_id, actor_user_id
    FROM pt.case_event
    ORDER BY occurred_at DESC;
ELSE
    SELECT N'pt.case_event missing' AS note;