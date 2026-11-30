/*
  local_dev_tech_coe_assignments.sql
  PROPOSED — local development only. Execute manually in SSMS 22 on PriceTrack_Dev.

  Ensures each of the 15 pt.pricing_case rows has exactly one
  assignment_role = N'Tech COE' for Aarav Rao (aarav.rao@example.com).

  If any Tech COE row already references a different user, this script STOPS
  (no automatic UPDATE/DELETE). Remove or correct conflicting rows manually, then re-run.

  Preserves Client Partner, BU Head, and Sales assignments.
  Does NOT modify passwords, dbo.access_* grants, pricing data, or versions.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    THROW 59300, N'This script must run on database PriceTrack_Dev only.', 1;
END;

IF OBJECT_ID(N'pt.pricing_case', N'U') IS NULL
    THROW 59301, N'Missing pt.pricing_case', 1;
IF OBJECT_ID(N'pt.case_assignment', N'U') IS NULL
    THROW 59302, N'Missing pt.case_assignment', 1;
IF OBJECT_ID(N'dbo.auth_users', N'U') IS NULL
    THROW 59303, N'Missing dbo.auth_users', 1;

DECLARE @tcoe_email NVARCHAR(320) = N'aarav.rao@example.com';
DECLARE @tcoe_role NVARCHAR(64) = N'Tech COE';
DECLARE @persona_role NVARCHAR(64) = N'tech_coe';

DECLARE @aarav_user_id UNIQUEIDENTIFIER;
DECLARE @case_count INT;

SELECT @aarav_user_id = u.id
FROM dbo.auth_users AS u
WHERE LOWER(u.email) = LOWER(@tcoe_email) AND u.status = N'active';

IF @aarav_user_id IS NULL
    THROW 59304, N'Active dbo.auth_users row not found for aarav.rao@example.com', 1;

IF NOT EXISTS (
    SELECT 1
    FROM dbo.user_roles AS ur
    WHERE ur.user_id = @aarav_user_id AND ur.is_active = 1 AND ur.role = @persona_role
)
    THROW 59305, N'Aarav Rao has no active dbo.user_roles row with role tech_coe.', 1;

SELECT @case_count = COUNT(*) FROM pt.pricing_case;
IF @case_count <> 15
BEGIN
    DECLARE @msg NVARCHAR(400) = CONCAT(
        N'Expected 15 pricing cases; found ', CAST(@case_count AS NVARCHAR(16)), N'.'
    );
    THROW 59306, @msg, 1;
END;

PRINT N'--- Pre-execution: pricing cases and assignment role counts ---';

SELECT @case_count AS total_pricing_cases;

SELECT ca.assignment_role, COUNT(*) AS row_count
FROM pt.case_assignment AS ca
WHERE ca.case_id IN (SELECT case_id FROM pt.pricing_case)
GROUP BY ca.assignment_role
ORDER BY ca.assignment_role;

PRINT N'--- Existing Tech COE assignments (all cases) ---';

SELECT
    pc.case_id,
    pc.proposal_number,
    ca.assignment_role,
    u.email,
    COALESCE(NULLIF(LTRIM(RTRIM(u.display_name)), N''), u.email) AS display_name,
    ca.assigned_at
FROM pt.case_assignment AS ca
INNER JOIN pt.pricing_case AS pc ON pc.case_id = ca.case_id
INNER JOIN dbo.auth_users AS u ON u.id = ca.user_id
WHERE ca.assignment_role = @tcoe_role
ORDER BY pc.created_at, pc.case_id;

/* Duplicate Tech COE rows on a single case. */
IF EXISTS (
    SELECT ca.case_id
    FROM pt.case_assignment AS ca
    INNER JOIN pt.pricing_case AS pc ON pc.case_id = ca.case_id
    WHERE ca.assignment_role = @tcoe_role
    GROUP BY ca.case_id
    HAVING COUNT(*) > 1
)
    THROW 59307, N'Duplicate Tech COE assignment rows exist for at least one case. Resolve manually.', 1;

/* Conflict: Tech COE assigned to someone other than Aarav. */
IF EXISTS (
    SELECT 1
    FROM pt.case_assignment AS ca
    INNER JOIN pt.pricing_case AS pc ON pc.case_id = ca.case_id
    WHERE ca.assignment_role = @tcoe_role AND ca.user_id <> @aarav_user_id
)
BEGIN
    PRINT N'*** CONFLICT — Tech COE assigned to a user other than Aarav Rao ***';
    SELECT
        pc.case_id,
        pc.proposal_number,
        u.email AS conflicting_email,
        COALESCE(NULLIF(LTRIM(RTRIM(u.display_name)), N''), u.email) AS conflicting_name
    FROM pt.case_assignment AS ca
    INNER JOIN pt.pricing_case AS pc ON pc.case_id = ca.case_id
    INNER JOIN dbo.auth_users AS u ON u.id = ca.user_id
    WHERE ca.assignment_role = @tcoe_role AND ca.user_id <> @aarav_user_id
    ORDER BY pc.created_at, pc.case_id;

    THROW 59308,
        N'Conflicting Tech COE assignment exists. Delete or reassign conflicting rows manually, then re-run this script.',
        1;
END;

BEGIN TRY
    BEGIN TRANSACTION;

    INSERT INTO pt.case_assignment (assignment_id, case_id, user_id, assignment_role, assigned_at)
    SELECT
        NEWID(),
        pc.case_id,
        @aarav_user_id,
        @tcoe_role,
        SYSUTCDATETIME()
    FROM pt.pricing_case AS pc
    WHERE NOT EXISTS (
        SELECT 1
        FROM pt.case_assignment AS a
        WHERE a.case_id = pc.case_id
          AND a.assignment_role = @tcoe_role
    );

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;

PRINT N'--- Post-execution verification ---';

SELECT @case_count AS total_pricing_cases;

SELECT COUNT(*) AS cases_with_any_tech_coe
FROM pt.pricing_case AS pc
WHERE EXISTS (
    SELECT 1 FROM pt.case_assignment AS a
    WHERE a.case_id = pc.case_id AND a.assignment_role = @tcoe_role
);

SELECT COUNT(*) AS cases_with_tech_coe_aarav
FROM pt.pricing_case AS pc
WHERE EXISTS (
    SELECT 1 FROM pt.case_assignment AS a
    WHERE a.case_id = pc.case_id
      AND a.assignment_role = @tcoe_role
      AND a.user_id = @aarav_user_id
);

SELECT COUNT(*) AS cases_missing_tech_coe
FROM pt.pricing_case AS pc
WHERE NOT EXISTS (
    SELECT 1 FROM pt.case_assignment AS a
    WHERE a.case_id = pc.case_id AND a.assignment_role = @tcoe_role
);

SELECT COUNT(*) AS cases_with_duplicate_tech_coe
FROM (
    SELECT ca.case_id
    FROM pt.case_assignment AS ca
    INNER JOIN pt.pricing_case AS pc ON pc.case_id = ca.case_id
    WHERE ca.assignment_role = @tcoe_role
    GROUP BY ca.case_id
    HAVING COUNT(*) > 1
) AS d;

SELECT
    (SELECT COUNT(*) FROM pt.case_assignment AS ca
     INNER JOIN pt.pricing_case AS pc ON pc.case_id = ca.case_id
     WHERE ca.assignment_role = N'Client Partner') AS client_partner_rows,
    (SELECT COUNT(*) FROM pt.case_assignment AS ca
     INNER JOIN pt.pricing_case AS pc ON pc.case_id = ca.case_id
     WHERE ca.assignment_role = N'BU Head') AS bu_head_rows,
    (SELECT COUNT(*) FROM pt.case_assignment AS ca
     INNER JOIN pt.pricing_case AS pc ON pc.case_id = ca.case_id
     WHERE ca.assignment_role = N'Sales') AS sales_rows,
    (SELECT COUNT(*) FROM pt.case_assignment AS ca
     INNER JOIN pt.pricing_case AS pc ON pc.case_id = ca.case_id
     WHERE ca.assignment_role = @tcoe_role) AS tech_coe_rows;

SELECT N'Expected: cases_with_tech_coe_aarav = 15, cases_missing_tech_coe = 0, cases_with_duplicate_tech_coe = 0'
    AS acceptance_check;

PRINT N'--- Per-case Tech COE detail ---';

SELECT
    pc.case_id,
    pc.proposal_number,
    u.email AS tech_coe_email,
    COALESCE(NULLIF(LTRIM(RTRIM(u.display_name)), N''), u.email) AS tech_coe_name,
    ca.assignment_role
FROM pt.pricing_case AS pc
LEFT JOIN pt.case_assignment AS ca
    ON ca.case_id = pc.case_id AND ca.assignment_role = @tcoe_role
LEFT JOIN dbo.auth_users AS u ON u.id = ca.user_id
ORDER BY pc.created_at, pc.case_id;