/*
  local_dev_demo_financial_access_grant.sql
  PriceTrack_Dev — supplemental financial_view for nine @example.com demo personas.

  Grants dbo.user_roles.role = financial_view only (pricing:financial:view).
  Does not grant admin, approval, or write permissions.

  HR SPOC rows (hr.spoc1 / hr.spoc2): backend honors financial_view only when
  PriceTrack_Dev + local dev policy + nine-persona roster (not production HR).

  Run PREVIEW batch first. Set @CONFIRM_APPLY = 1 in APPLY batch after review.

  Idempotent. Transactional. Cursor does not execute.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

PRINT N'=== PREVIEW — nine development personas ===';
DECLARE @emails TABLE (
    sort_order tinyint NOT NULL,
    email nvarchar(320) NOT NULL PRIMARY KEY,
    display_label nvarchar(64) NOT NULL
);
INSERT INTO @emails (sort_order, email, display_label)
VALUES
    (1, N'aarav.rao@example.com', N'Aarav Rao — Tech COE'),
    (2, N'priya.menon@example.com', N'Priya Menon — Client Partner'),
    (3, N'neha.kapoor@example.com', N'Neha Kapoor — BU Head'),
    (4, N'evp@example.com', N'EVP'),
    (5, N'ceo@example.com', N'CEO'),
    (6, N'sales.lead@example.com', N'Sales Lead'),
    (7, N'hr.spoc1@example.com', N'HR SPOC 1'),
    (8, N'hr.spoc2@example.com', N'HR SPOC 2'),
    (9, N'asha.verma@example.com', N'Asha Verma — Admin');

SELECT
    e.display_label,
    u.id AS user_id,
    u.email,
    u.status,
    CASE WHEN EXISTS (
        SELECT 1 FROM dbo.user_roles AS ur
        WHERE ur.user_id = u.id AND ur.role = N'financial_view' AND ur.is_active = 1
    ) THEN N'already_granted' ELSE N'will_grant' END AS financial_view_action
FROM @emails AS e
LEFT JOIN dbo.auth_users AS u ON LOWER(u.email) = LOWER(e.email)
ORDER BY e.sort_order;

PRINT N'=== PREVIEW — pricing:financial:view catalog ===';
SELECT permission_key, label, is_sensitive
FROM dbo.access_permission
WHERE permission_key = N'pricing:financial:view';

SELECT role_key, is_active FROM dbo.access_role WHERE role_key = N'financial_view';

PRINT N'=== PREVIEW — missing active auth users (blocking APPLY) ===';
SELECT e.display_label, e.email
FROM @emails AS e
WHERE NOT EXISTS (
    SELECT 1 FROM dbo.auth_users AS u
    WHERE LOWER(u.email) = LOWER(e.email) AND u.status = N'active'
);

GO

/* ----- APPLY (set @CONFIRM_APPLY = 1) ----- */
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59830, N'This script must run on PriceTrack_Dev only.', 1;

DECLARE @CONFIRM_APPLY bit = 0; /* Set to 1 after PREVIEW approval */

IF @CONFIRM_APPLY = 0
BEGIN
    SELECT N'Set @CONFIRM_APPLY = 1 in APPLY batch to insert financial_view roles' AS instruction;
    RETURN;
END;

DECLARE @emails TABLE (email nvarchar(320) NOT NULL PRIMARY KEY);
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

BEGIN TRY
    BEGIN TRANSACTION;

    IF NOT EXISTS (SELECT 1 FROM dbo.access_permission WHERE permission_key = N'pricing:financial:view')
        THROW 59831, N'Missing pricing:financial:view — run local_dev_admin_edit_schema.sql first', 1;

    IF NOT EXISTS (SELECT 1 FROM dbo.access_role WHERE role_key = N'financial_view' AND is_active = 1)
        THROW 59832, N'Missing financial_view role — run local_dev_admin_edit_schema.sql first', 1;

    IF EXISTS (
        SELECT 1 FROM @emails AS e
        WHERE NOT EXISTS (
            SELECT 1 FROM dbo.auth_users AS u
            WHERE LOWER(u.email) = LOWER(e.email) AND u.status = N'active'
        )
    )
        THROW 59833, N'One or more demo personas missing from dbo.auth_users', 1;

    INSERT INTO dbo.user_roles (user_id, role, is_active, created_at)
    SELECT u.id, N'financial_view', 1, SYSUTCDATETIME()
    FROM @emails AS e
    INNER JOIN dbo.auth_users AS u ON LOWER(u.email) = LOWER(e.email) AND u.status = N'active'
    WHERE NOT EXISTS (
        SELECT 1 FROM dbo.user_roles AS ur
        WHERE ur.user_id = u.id AND ur.role = N'financial_view'
    );

    UPDATE ur
    SET is_active = 1
    FROM dbo.user_roles AS ur
    INNER JOIN dbo.auth_users AS u ON u.id = ur.user_id
    INNER JOIN @emails AS e ON LOWER(e.email) = LOWER(u.email)
    WHERE ur.role = N'financial_view' AND ur.is_active = 0;

    DECLARE @granted int = @@ROWCOUNT;

    COMMIT TRANSACTION;

    SELECT @granted AS rows_inserted_or_reactivated, N'Committed' AS transaction_status;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    SELECT ERROR_NUMBER() AS error_number, ERROR_MESSAGE() AS error_message;
    THROW;
END CATCH;

GO

SET NOCOUNT ON;
IF DB_NAME() <> N'PriceTrack_Dev'
    RETURN;

PRINT N'=== AFTER — financial_view on nine personas ===';
SELECT
    u.email,
    u.display_name,
    ur.role,
    ur.is_active,
    ur.created_at
FROM dbo.auth_users AS u
INNER JOIN dbo.user_roles AS ur ON ur.user_id = u.id AND ur.role = N'financial_view'
WHERE LOWER(u.email) LIKE N'%@example.com'
ORDER BY u.email;