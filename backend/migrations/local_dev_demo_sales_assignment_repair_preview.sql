/*
  local_dev_demo_sales_assignment_repair_preview.sql
  READ-ONLY preview — remap 15 stale pt.case_assignment (Sales) rows to active Sales Lead.

  Database: PriceTrack_Dev only.
  Target: PT5A-2026-0001 … PT5A-2026-0015 (exactly 15 cases).

  Cursor does not execute this script.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59501, N'This script must run on PriceTrack_Dev only.', 1;

DECLARE @SalesLeadEmail nvarchar(320) = N'sales.lead@example.com';
DECLARE @SalesLeadId uniqueidentifier = N'EC4DB569-7C19-4109-A51F-A2E7EF53334C';
DECLARE @SalesRole nvarchar(64) = N'Sales';
DECLARE @PermDecide nvarchar(96) = N'pricing:approval:decide';
DECLARE @ExpectedProposalCount int = 15;
DECLARE @ExpectedStaleCount int = 15;

DECLARE @StaleUsers TABLE (user_id uniqueidentifier NOT NULL PRIMARY KEY);
INSERT INTO @StaleUsers (user_id) VALUES
    (N'A9F2BFE4-AB67-5F2F-A389-7ECE94A8D61B'),
    (N'AE110E21-E1FF-512C-804F-36B39F0CBDED'),
    (N'F5D5CF37-E21F-55C5-B238-C9E59F730BD4'),
    (N'F29AB601-6DD4-5D06-A720-C309CE68B6CE');

DECLARE @TargetProposals TABLE (proposal_number nvarchar(64) NOT NULL PRIMARY KEY);
INSERT INTO @TargetProposals (proposal_number) VALUES
    (N'PT5A-2026-0001'), (N'PT5A-2026-0002'), (N'PT5A-2026-0003'),
    (N'PT5A-2026-0004'), (N'PT5A-2026-0005'), (N'PT5A-2026-0006'),
    (N'PT5A-2026-0007'), (N'PT5A-2026-0008'), (N'PT5A-2026-0009'),
    (N'PT5A-2026-0010'), (N'PT5A-2026-0011'), (N'PT5A-2026-0012'),
    (N'PT5A-2026-0013'), (N'PT5A-2026-0014'), (N'PT5A-2026-0015');

/* --- Schema preflight (fail closed) --- */
DECLARE @RequiredObjects TABLE (obj sysname NOT NULL PRIMARY KEY);
INSERT INTO @RequiredObjects (obj) VALUES
    (N'pt.pricing_case'),
    (N'pt.case_assignment'),
    (N'dbo.auth_users'),
    (N'dbo.user_roles'),
    (N'dbo.access_permission'),
    (N'dbo.access_role'),
    (N'dbo.access_role_permission'),
    (N'pt.case_event');

SELECT N'schema_object_missing' AS guard, o.obj AS object_name
FROM @RequiredObjects AS o
WHERE OBJECT_ID(o.obj, N'U') IS NULL;

IF EXISTS (SELECT 1 FROM @RequiredObjects AS o WHERE OBJECT_ID(o.obj, N'U') IS NULL)
    THROW 59500, N'Schema preflight failed — mandatory table missing (see schema_object_missing).', 1;

DECLARE @RequiredColumns TABLE (table_name sysname NOT NULL, column_name sysname NOT NULL, PRIMARY KEY (table_name, column_name));
INSERT INTO @RequiredColumns (table_name, column_name) VALUES
    (N'pt.case_assignment', N'assignment_id'),
    (N'pt.case_assignment', N'case_id'),
    (N'pt.case_assignment', N'user_id'),
    (N'pt.case_assignment', N'assignment_role'),
    (N'pt.case_assignment', N'assigned_at'),
    (N'dbo.auth_users', N'id'),
    (N'dbo.auth_users', N'email'),
    (N'dbo.auth_users', N'status'),
    (N'dbo.user_roles', N'user_id'),
    (N'dbo.user_roles', N'role'),
    (N'dbo.user_roles', N'is_active'),
    (N'pt.case_event', N'event_id'),
    (N'pt.case_event', N'case_id'),
    (N'pt.case_event', N'actor_user_id'),
    (N'pt.case_event', N'event_type'),
    (N'pt.case_event', N'details_json'),
    (N'pt.case_event', N'occurred_at');

SELECT N'schema_column_missing' AS guard, rc.table_name, rc.column_name
FROM @RequiredColumns AS rc
LEFT JOIN sys.columns AS c
    ON c.object_id = OBJECT_ID(rc.table_name) AND c.name = rc.column_name
WHERE c.column_id IS NULL;

IF EXISTS (
    SELECT 1
    FROM @RequiredColumns AS rc
    LEFT JOIN sys.columns AS c ON c.object_id = OBJECT_ID(rc.table_name) AND c.name = rc.column_name
    WHERE c.column_id IS NULL
)
    THROW 59500, N'Schema preflight failed — mandatory column missing.', 1;

/* --- Sales Lead eligibility --- */
DECLARE @DecideSeeded bit = CASE
    WHEN EXISTS (SELECT 1 FROM dbo.access_permission WHERE permission_key = @PermDecide) THEN 1
    ELSE 0
END;

SELECT N'target_sales_lead_account' AS section,
       u.id,
       u.email,
       u.status,
       u.display_name
FROM dbo.auth_users AS u
WHERE u.id = @SalesLeadId;

SELECT N'target_sales_lead_roles' AS section, ur.role, ur.is_active
FROM dbo.user_roles AS ur
WHERE ur.user_id = @SalesLeadId;

SELECT N'target_sales_lead_decide_grant' AS section,
       @DecideSeeded AS decide_permission_seeded,
       CASE WHEN @DecideSeeded = 0 THEN N'skipped_not_seeded'
            WHEN EXISTS (
                SELECT 1
                FROM dbo.user_roles AS ur
                INNER JOIN dbo.access_role AS ar ON ar.role_key = ur.role AND ar.is_active = 1
                INNER JOIN dbo.access_role_permission AS rp ON rp.role_key = ar.role_key AND rp.permission_key = @PermDecide
                WHERE ur.user_id = @SalesLeadId AND ur.is_active = 1
            ) THEN N'ok'
            ELSE N'missing_decide_grant'
       END AS decide_grant_status;

SELECT N'sales_lead_eligibility_guards' AS section,
       CASE WHEN EXISTS (
           SELECT 1 FROM dbo.auth_users
           WHERE id = @SalesLeadId AND status = N'active' AND LOWER(email) = LOWER(@SalesLeadEmail)
       ) THEN N'ok' ELSE N'auth_inactive_or_email_mismatch' END AS auth_guard,
       CASE WHEN EXISTS (
           SELECT 1 FROM dbo.user_roles
           WHERE user_id = @SalesLeadId AND is_active = 1 AND role IN (N'sales', N'sales_lead')
       ) THEN N'ok' ELSE N'missing_sales_lead_role' END AS role_guard,
       CASE WHEN EXISTS (
           SELECT 1 FROM dbo.user_roles
           WHERE user_id = @SalesLeadId AND is_active = 1 AND role = N'reviewer'
       ) AND NOT EXISTS (
           SELECT 1 FROM dbo.user_roles
           WHERE user_id = @SalesLeadId AND is_active = 1 AND role IN (N'sales', N'sales_lead')
       ) THEN N'reviewer_only_insufficient' ELSE N'ok' END AS reviewer_only_guard,
       CASE WHEN @DecideSeeded = 0 THEN N'skipped'
            WHEN EXISTS (
                SELECT 1
                FROM dbo.user_roles AS ur
                INNER JOIN dbo.access_role_permission AS rp ON rp.role_key = ur.role AND rp.permission_key = @PermDecide
                WHERE ur.user_id = @SalesLeadId AND ur.is_active = 1
            ) THEN N'ok' ELSE N'decide_required_missing' END AS decide_guard;

IF NOT EXISTS (
    SELECT 1 FROM dbo.auth_users WHERE id = @SalesLeadId AND status = N'active' AND LOWER(email) = LOWER(@SalesLeadEmail)
)
    THROW 59502, N'GUARD FAILED: Active Sales Lead account not found at expected dbo.auth_users.id.', 1;

IF NOT EXISTS (
    SELECT 1 FROM dbo.user_roles
    WHERE user_id = @SalesLeadId AND is_active = 1 AND role IN (N'sales', N'sales_lead')
)
    THROW 59503, N'GUARD FAILED: Sales Lead requires active dbo.user_roles.role sales or sales_lead (reviewer alone is insufficient).', 1;

IF @DecideSeeded = 1 AND NOT EXISTS (
    SELECT 1
    FROM dbo.user_roles AS ur
    INNER JOIN dbo.access_role_permission AS rp ON rp.role_key = ur.role AND rp.permission_key = @PermDecide
    WHERE ur.user_id = @SalesLeadId AND ur.is_active = 1
)
    THROW 59504, N'GUARD FAILED: pricing:approval:decide is seeded but not granted to Sales Lead roles.', 1;

/* --- Scope: exactly 15 demo cases --- */
SELECT N'demo_cases' AS section, pc.proposal_number, pc.case_id, pc.case_status
FROM pt.pricing_case AS pc
INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
ORDER BY pc.proposal_number;

DECLARE @CaseCount int;
SELECT @CaseCount = COUNT(*)
FROM pt.pricing_case AS pc
INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number;

SELECT N'case_count_guard' AS section, @CaseCount AS found, @ExpectedProposalCount AS expected,
       CASE WHEN @CaseCount = @ExpectedProposalCount THEN N'ok' ELSE N'case_count_mismatch' END AS status;

IF @CaseCount <> @ExpectedProposalCount
    THROW 59505, N'GUARD FAILED: Expected exactly 15 pricing cases for target proposals.', 1;

/* --- Sales assignment shape --- */
SELECT N'missing_sales_assignment' AS section, tp.proposal_number
FROM @TargetProposals AS tp
INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = tp.proposal_number
WHERE NOT EXISTS (
    SELECT 1 FROM pt.case_assignment AS ca
    WHERE ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
);

IF EXISTS (
    SELECT 1
    FROM @TargetProposals AS tp
    INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = tp.proposal_number
    WHERE NOT EXISTS (
        SELECT 1 FROM pt.case_assignment AS ca
        WHERE ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
    )
)
    THROW 59506, N'GUARD FAILED: One or more target cases lack a Sales assignment row.', 1;

SELECT N'duplicate_sales_assignment' AS section, pc.proposal_number, COUNT(*) AS sales_rows
FROM pt.pricing_case AS pc
INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
INNER JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
GROUP BY pc.proposal_number
HAVING COUNT(*) <> 1;

IF EXISTS (
    SELECT pc.proposal_number
    FROM pt.pricing_case AS pc
    INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
    INNER JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
    GROUP BY pc.proposal_number
    HAVING COUNT(*) <> 1
)
    THROW 59507, N'GUARD FAILED: Each target case must have exactly one Sales assignment.', 1;

SELECT N'current_sales_assignments' AS section,
       pc.proposal_number,
       ca.assignment_id,
       ca.user_id AS current_user_id,
       u.email AS current_email,
       CASE
           WHEN su.user_id IS NOT NULL THEN N'stale_known_id'
           WHEN u.id IS NULL THEN N'missing_auth_user'
           WHEN ca.user_id = @SalesLeadId THEN N'already_correct'
           ELSE N'other_user'
       END AS bucket
FROM pt.pricing_case AS pc
INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
INNER JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
LEFT JOIN dbo.auth_users AS u ON u.id = ca.user_id
LEFT JOIN @StaleUsers AS su ON su.user_id = ca.user_id
ORDER BY pc.proposal_number;

DECLARE @StaleCount int;
SELECT @StaleCount = COUNT(*)
FROM pt.pricing_case AS pc
INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
INNER JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
INNER JOIN @StaleUsers AS su ON su.user_id = ca.user_id;

SELECT N'stale_assignment_summary' AS section,
       @StaleCount AS stale_rows_found,
       @ExpectedStaleCount AS stale_rows_expected,
       CASE WHEN @StaleCount = @ExpectedStaleCount THEN N'ok' ELSE N'stale_count_mismatch' END AS status;

IF @StaleCount <> @ExpectedStaleCount
    THROW 59508, N'GUARD FAILED: Expected exactly 15 stale Sales assignments (known stale user_id set).', 1;

SELECT N'proposed_updates' AS section,
       pc.proposal_number,
       ca.case_id,
       ca.assignment_id,
       ca.user_id AS from_user_id,
       @SalesLeadId AS to_user_id
FROM pt.pricing_case AS pc
INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
INNER JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
INNER JOIN @StaleUsers AS su ON su.user_id = ca.user_id
ORDER BY pc.proposal_number;

SELECT N'missing_sales_assignment_rows' AS section, tp.proposal_number, pc.case_id
FROM @TargetProposals AS tp
INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = tp.proposal_number
LEFT JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
WHERE ca.assignment_id IS NULL;

PRINT N'Preview complete. Configure @RepairOperatorUserId (admin) in apply script.';
PRINT N'Next: local_dev_demo_sales_assignment_repair_apply.sql (@ConfirmApply=1, @Execute=0, then @Execute=1).';