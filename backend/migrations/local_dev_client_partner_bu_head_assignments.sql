/*
  local_dev_client_partner_bu_head_assignments.sql
  PROPOSED — local development only. Execute manually in SSMS 22 on PriceTrack_Dev.

  Adds synthetic case-scoped mapping rows:
    assignment_role = N'Client Partner' → Priya Menon (priya.menon@example.com)
    assignment_role = N'BU Head'         → Neha Kapoor (neha.kapoor@example.com)
  for all existing pt.pricing_case rows.

  Preserves existing Sales and Tech COE assignments (insert-only).
  Does NOT modify passwords, dbo.access_*, or pricing/financial tables.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    THROW 59200, N'This script must run on database PriceTrack_Dev only.', 1;
END;

IF OBJECT_ID(N'pt.pricing_case', N'U') IS NULL
    THROW 59201, N'Missing pt.pricing_case', 1;
IF OBJECT_ID(N'pt.case_assignment', N'U') IS NULL
    THROW 59202, N'Missing pt.case_assignment', 1;
IF OBJECT_ID(N'dbo.auth_users', N'U') IS NULL
    THROW 59203, N'Missing dbo.auth_users', 1;

DECLARE @cp_email NVARCHAR(320) = N'priya.menon@example.com';
DECLARE @bh_email NVARCHAR(320) = N'neha.kapoor@example.com';
DECLARE @cp_role NVARCHAR(64) = N'Client Partner';
DECLARE @bh_role NVARCHAR(64) = N'BU Head';

DECLARE @cp_user_id UNIQUEIDENTIFIER;
DECLARE @bh_user_id UNIQUEIDENTIFIER;
DECLARE @case_count INT;

SELECT @cp_user_id = u.id
FROM dbo.auth_users AS u
WHERE LOWER(u.email) = LOWER(@cp_email) AND u.status = N'active';

SELECT @bh_user_id = u.id
FROM dbo.auth_users AS u
WHERE LOWER(u.email) = LOWER(@bh_email) AND u.status = N'active';

IF @cp_user_id IS NULL
    THROW 59204, N'Active dbo.auth_users row not found for priya.menon@example.com', 1;
IF @bh_user_id IS NULL
    THROW 59205, N'Active dbo.auth_users row not found for neha.kapoor@example.com', 1;

SELECT @case_count = COUNT(*) FROM pt.pricing_case;
IF @case_count <> 15
BEGIN
    DECLARE @msg NVARCHAR(400) = CONCAT(
        N'Expected 15 pricing cases before assignment seed; found ', CAST(@case_count AS NVARCHAR(16)), N'.'
    );
    THROW 59206, @msg, 1;
END;

/* Optional persona role visibility (does not grant case assignment by itself). */
IF NOT EXISTS (
    SELECT 1
    FROM dbo.user_roles AS ur
    WHERE ur.user_id = @cp_user_id AND ur.is_active = 1
)
    THROW 59207, N'Priya Menon has no active dbo.user_roles row.', 1;

IF NOT EXISTS (
    SELECT 1
    FROM dbo.user_roles AS ur
    WHERE ur.user_id = @bh_user_id AND ur.is_active = 1
)
    THROW 59208, N'Neha Kapoor has no active dbo.user_roles row.', 1;

PRINT N'--- Pre-execution: case count and existing mapping roles ---';

SELECT @case_count AS pricing_case_count;

SELECT ca.assignment_role, COUNT(*) AS row_count
FROM pt.case_assignment AS ca
WHERE ca.case_id IN (SELECT case_id FROM pt.pricing_case)
GROUP BY ca.assignment_role
ORDER BY ca.assignment_role;

/* Abort when another user already holds Client Partner or BU Head on any case. */
IF EXISTS (
    SELECT 1
    FROM pt.case_assignment AS ca
    INNER JOIN pt.pricing_case AS pc ON pc.case_id = ca.case_id
    WHERE ca.assignment_role = @cp_role AND ca.user_id <> @cp_user_id
)
    THROW 59209, N'Conflicting Client Partner assignment exists for at least one case (different user).', 1;

IF EXISTS (
    SELECT 1
    FROM pt.case_assignment AS ca
    INNER JOIN pt.pricing_case AS pc ON pc.case_id = ca.case_id
    WHERE ca.assignment_role = @bh_role AND ca.user_id <> @bh_user_id
)
    THROW 59210, N'Conflicting BU Head assignment exists for at least one case (different user).', 1;

BEGIN TRY
    BEGIN TRANSACTION;

    INSERT INTO pt.case_assignment (assignment_id, case_id, user_id, assignment_role, assigned_at)
    SELECT
        NEWID(),
        pc.case_id,
        @cp_user_id,
        @cp_role,
        SYSUTCDATETIME()
    FROM pt.pricing_case AS pc
    WHERE NOT EXISTS (
        SELECT 1
        FROM pt.case_assignment AS a
        WHERE a.case_id = pc.case_id
          AND a.assignment_role = @cp_role
    );

    INSERT INTO pt.case_assignment (assignment_id, case_id, user_id, assignment_role, assigned_at)
    SELECT
        NEWID(),
        pc.case_id,
        @bh_user_id,
        @bh_role,
        SYSUTCDATETIME()
    FROM pt.pricing_case AS pc
    WHERE NOT EXISTS (
        SELECT 1
        FROM pt.case_assignment AS a
        WHERE a.case_id = pc.case_id
          AND a.assignment_role = @bh_role
    );

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;

PRINT N'--- Post-execution verification (all 15 cases) ---';

SELECT
    pc.case_id,
    pc.proposal_number,
    cp.assignment_role AS client_partner_role,
    cp_u.email AS client_partner_email,
    COALESCE(NULLIF(LTRIM(RTRIM(cp_u.display_name)), N''), cp_u.email) AS client_partner_name,
    bh.assignment_role AS bu_head_role,
    bh_u.email AS bu_head_email,
    COALESCE(NULLIF(LTRIM(RTRIM(bh_u.display_name)), N''), bh_u.email) AS bu_head_name
FROM pt.pricing_case AS pc
LEFT JOIN pt.case_assignment AS cp
    ON cp.case_id = pc.case_id AND cp.assignment_role = @cp_role
LEFT JOIN dbo.auth_users AS cp_u ON cp_u.id = cp.user_id
LEFT JOIN pt.case_assignment AS bh
    ON bh.case_id = pc.case_id AND bh.assignment_role = @bh_role
LEFT JOIN dbo.auth_users AS bh_u ON bh_u.id = bh.user_id
ORDER BY pc.created_at, pc.case_id;

SELECT
    COUNT(*) AS cases_with_client_partner
FROM pt.pricing_case AS pc
WHERE EXISTS (
    SELECT 1 FROM pt.case_assignment AS a
    WHERE a.case_id = pc.case_id AND a.assignment_role = @cp_role AND a.user_id = @cp_user_id
);

SELECT
    COUNT(*) AS cases_with_bu_head
FROM pt.pricing_case AS pc
WHERE EXISTS (
    SELECT 1 FROM pt.case_assignment AS a
    WHERE a.case_id = pc.case_id AND a.assignment_role = @bh_role AND a.user_id = @bh_user_id
);

SELECT N'Expected: cases_with_client_partner = 15 AND cases_with_bu_head = 15' AS acceptance_check;

PRINT N'--- Existing Sales / Tech COE rows (unchanged inserts only) ---';

SELECT ca.assignment_role, COUNT(*) AS row_count
FROM pt.case_assignment AS ca
WHERE ca.case_id IN (SELECT case_id FROM pt.pricing_case)
GROUP BY ca.assignment_role
ORDER BY ca.assignment_role;