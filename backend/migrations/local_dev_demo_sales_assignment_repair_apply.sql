/*
  local_dev_demo_sales_assignment_repair_apply.sql
  CONTROLLED APPLY — remap 15 stale Sales assignments to Sales Lead (dbo.auth_users.id).

  Configure @RepairOperatorUserId to an active admin repair operator (NOT the Sales Lead recipient).
  Requires @ConfirmApply = 1. @Execute = 0 = dry-run rollback after verification.

  Audit: append-only pt.case_event (OperatorDataRepair).

  Cursor does not execute this script.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59511, N'This script must run on PriceTrack_Dev only.', 1;

DECLARE @ConfirmApply bit = 0;
DECLARE @Execute bit = 0;
DECLARE @RepairOperatorUserId uniqueidentifier = NULL;
DECLARE @OperatorNote nvarchar(512) = N'Remap stale demo Sales assignments to sales.lead@example.com';
DECLARE @SalesLeadEmail nvarchar(320) = N'sales.lead@example.com';
DECLARE @SalesLeadId uniqueidentifier = N'EC4DB569-7C19-4109-A51F-A2E7EF53334C';
DECLARE @SalesRole nvarchar(64) = N'Sales';
DECLARE @PermDecide nvarchar(96) = N'pricing:approval:decide';
DECLARE @PermAdminWrite nvarchar(96) = N'pricing:admin:write';
DECLARE @ExpectedStaleCount int = 15;
DECLARE @ExpectedProposalCount int = 15;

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

/* --- Schema preflight (apply must not depend on preview) --- */
DECLARE @ReqObjects TABLE (obj sysname NOT NULL PRIMARY KEY);
INSERT INTO @ReqObjects (obj) VALUES
    (N'pt.pricing_case'), (N'pt.case_assignment'), (N'pt.case_event'),
    (N'dbo.auth_users'), (N'dbo.user_roles'), (N'dbo.access_role'),
    (N'dbo.access_permission'), (N'dbo.access_role_permission');

IF EXISTS (SELECT 1 FROM @ReqObjects AS o WHERE OBJECT_ID(o.obj, N'U') IS NULL)
    THROW 59500, N'Schema preflight failed — mandatory table missing.', 1;

DECLARE @ReqColumns TABLE (table_name sysname NOT NULL, column_name sysname NOT NULL, PRIMARY KEY (table_name, column_name));
INSERT INTO @ReqColumns (table_name, column_name) VALUES
    (N'pt.case_assignment', N'assignment_id'), (N'pt.case_assignment', N'case_id'),
    (N'pt.case_assignment', N'user_id'), (N'pt.case_assignment', N'assignment_role'),
    (N'pt.case_event', N'event_id'), (N'pt.case_event', N'case_id'),
    (N'pt.case_event', N'actor_user_id'), (N'pt.case_event', N'event_type'),
    (N'pt.case_event', N'details_json'), (N'pt.case_event', N'occurred_at'),
    (N'dbo.auth_users', N'id'), (N'dbo.auth_users', N'status'),
    (N'dbo.user_roles', N'user_id'), (N'dbo.user_roles', N'role'), (N'dbo.user_roles', N'is_active'),
    (N'dbo.access_role', N'role_key'), (N'dbo.access_role', N'is_active');

IF EXISTS (
    SELECT 1 FROM @ReqColumns AS rc
    LEFT JOIN sys.columns AS c ON c.object_id = OBJECT_ID(rc.table_name) AND c.name = rc.column_name
    WHERE c.column_id IS NULL
)
    THROW 59500, N'Schema preflight failed — mandatory column missing.', 1;

IF @ConfirmApply <> 1
    THROW 59512, N'Set @ConfirmApply = 1 after preview guards pass.', 1;

IF @RepairOperatorUserId IS NULL
    THROW 59513, N'Set @RepairOperatorUserId to an active authorized repair operator (admin) dbo.auth_users.id.', 1;

IF @RepairOperatorUserId = @SalesLeadId
    THROW 59513, N'@RepairOperatorUserId must not be the Sales Lead account — use a distinct repair operator identity.', 1;

IF OBJECT_ID(N'pt.case_event', N'U') IS NULL
    THROW 59514, N'pt.case_event is required for durable audit trail.', 1;

DECLARE @DecideSeeded bit = CASE WHEN EXISTS (SELECT 1 FROM dbo.access_permission WHERE permission_key = @PermDecide) THEN 1 ELSE 0 END;
DECLARE @AdminWriteSeeded bit = CASE WHEN EXISTS (SELECT 1 FROM dbo.access_permission WHERE permission_key = @PermAdminWrite) THEN 1 ELSE 0 END;

IF NOT EXISTS (SELECT 1 FROM dbo.auth_users WHERE id = @RepairOperatorUserId AND status = N'active')
    THROW 59515, N'GUARD FAILED: Repair operator must be active in dbo.auth_users.', 1;

IF NOT EXISTS (
    SELECT 1
    FROM dbo.user_roles AS ur
    INNER JOIN dbo.access_role AS ar ON ar.role_key = ur.role AND ar.is_active = 1
    WHERE ur.user_id = @RepairOperatorUserId AND ur.is_active = 1 AND ur.role = N'admin'
)
    THROW 59516, N'GUARD FAILED: Repair operator requires active admin role on active access_role.', 1;

IF @AdminWriteSeeded = 1 AND NOT EXISTS (
    SELECT 1
    FROM dbo.user_roles AS ur
    INNER JOIN dbo.access_role AS ar ON ar.role_key = ur.role AND ar.is_active = 1
    INNER JOIN dbo.access_role_permission AS rp ON rp.role_key = ar.role_key AND rp.permission_key = @PermAdminWrite
    WHERE ur.user_id = @RepairOperatorUserId AND ur.is_active = 1
)
    THROW 59517, N'GUARD FAILED: pricing:admin:write is seeded but not granted to repair operator.', 1;

IF NOT EXISTS (
    SELECT 1 FROM dbo.auth_users
    WHERE id = @SalesLeadId AND status = N'active' AND LOWER(email) = LOWER(@SalesLeadEmail)
)
    THROW 59518, N'GUARD FAILED: Active Sales Lead account validation.', 1;

IF NOT EXISTS (
    SELECT 1
    FROM dbo.user_roles AS ur
    INNER JOIN dbo.access_role AS ar ON ar.role_key = ur.role AND ar.is_active = 1
    WHERE ur.user_id = @SalesLeadId AND ur.is_active = 1 AND ur.role IN (N'sales', N'sales_lead')
)
    THROW 59519, N'GUARD FAILED: Sales Lead role (sales/sales_lead) on active access_role.', 1;

IF @DecideSeeded = 1 AND NOT EXISTS (
    SELECT 1
    FROM dbo.user_roles AS ur
    INNER JOIN dbo.access_role AS ar ON ar.role_key = ur.role AND ar.is_active = 1
    INNER JOIN dbo.access_role_permission AS rp ON rp.role_key = ar.role_key AND rp.permission_key = @PermDecide
    WHERE ur.user_id = @SalesLeadId AND ur.is_active = 1
)
    THROW 59520, N'GUARD FAILED: pricing:approval:decide grant required for Sales Lead.', 1;

IF (SELECT COUNT(*) FROM pt.pricing_case AS pc INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number) <> @ExpectedProposalCount
    THROW 59521, N'GUARD FAILED: Expected 15 target pricing cases.', 1;

IF EXISTS (
    SELECT tp.proposal_number
    FROM @TargetProposals AS tp
    INNER JOIN pt.pricing_case AS pc ON pc.proposal_number = tp.proposal_number
    LEFT JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
    WHERE ca.assignment_id IS NULL
)
    THROW 59522, N'GUARD FAILED: Missing Sales assignment on one or more target cases.', 1;

IF EXISTS (
    SELECT pc.proposal_number
    FROM pt.pricing_case AS pc
    INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
    INNER JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
    GROUP BY pc.proposal_number
    HAVING COUNT(*) <> 1
)
    THROW 59523, N'GUARD FAILED: Each target case must have exactly one Sales assignment.', 1;

DECLARE @StaleCount int;
SELECT @StaleCount = COUNT(*)
FROM pt.pricing_case AS pc
INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
INNER JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
INNER JOIN @StaleUsers AS su ON su.user_id = ca.user_id;

IF @StaleCount <> @ExpectedStaleCount
    THROW 59524, N'GUARD FAILED: Expected exactly 15 stale Sales rows before apply.', 1;

BEGIN TRY
    BEGIN TRANSACTION;

    IF (SELECT COUNT(*) FROM pt.pricing_case AS pc WITH (UPDLOCK, HOLDLOCK)
        INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number) <> @ExpectedProposalCount
        THROW 59525, N'TXN GUARD FAILED: target case count changed.', 1;

    IF NOT EXISTS (
        SELECT 1 FROM dbo.auth_users WHERE id = @SalesLeadId AND status = N'active'
    )
        THROW 59526, N'TXN GUARD FAILED: Sales Lead inactive.', 1;

    IF @StaleCount <> (
        SELECT COUNT(*)
        FROM pt.pricing_case AS pc
        INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
        INNER JOIN pt.case_assignment AS ca WITH (UPDLOCK, ROWLOCK) ON ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
        INNER JOIN @StaleUsers AS su ON su.user_id = ca.user_id
    )
        THROW 59527, N'TXN GUARD FAILED: stale assignment count changed under lock.', 1;

    DECLARE @RepairRows TABLE (
        proposal_number nvarchar(64) NOT NULL,
        case_id uniqueidentifier NOT NULL,
        assignment_id uniqueidentifier NOT NULL,
        from_user_id uniqueidentifier NOT NULL,
        audit_event_id uniqueidentifier NOT NULL
    );

    INSERT INTO @RepairRows (proposal_number, case_id, assignment_id, from_user_id, audit_event_id)
    SELECT tp.proposal_number, pc.case_id, ca.assignment_id, ca.user_id, NEWID()
    FROM pt.pricing_case AS pc WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
    INNER JOIN pt.case_assignment AS ca WITH (UPDLOCK, ROWLOCK) ON ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
    INNER JOIN @StaleUsers AS su ON su.user_id = ca.user_id;

    IF (SELECT COUNT(*) FROM @RepairRows) <> @ExpectedStaleCount
        THROW 59528, N'TXN GUARD FAILED: repair row set count mismatch.', 1;

    INSERT INTO pt.case_event (event_id, case_id, actor_user_id, event_type, details_json, occurred_at)
    SELECT
        r.audit_event_id,
        r.case_id,
        @RepairOperatorUserId,
        N'OperatorDataRepair',
        (
            SELECT
                r.proposal_number AS proposal_number,
                @SalesRole AS assignment_role,
                CAST(r.from_user_id AS nvarchar(36)) AS from_user_id,
                CAST(@SalesLeadId AS nvarchar(36)) AS to_user_id,
                CAST(r.assignment_id AS nvarchar(36)) AS assignment_id,
                CAST(@RepairOperatorUserId AS nvarchar(36)) AS repair_operator_user_id,
                N'local_dev_demo_sales_assignment_repair_apply' AS script_name,
                @OperatorNote AS operator_note
            FOR JSON PATH, WITHOUT_ARRAY_WRAPPER
        ),
        SYSUTCDATETIME()
    FROM @RepairRows AS r;

    IF @@ROWCOUNT <> @ExpectedStaleCount
        THROW 59529, N'Audit insert row count mismatch.', 1;

    IF (
        SELECT COUNT(*)
        FROM pt.case_event AS ce
        INNER JOIN @RepairRows AS r ON r.audit_event_id = ce.event_id
        WHERE ce.event_type = N'OperatorDataRepair' AND ce.actor_user_id = @RepairOperatorUserId
    ) <> @ExpectedStaleCount
        THROW 59530, N'Audit verification failed: expected 15 OperatorDataRepair events by event_id.', 1;

    UPDATE ca
    SET ca.user_id = @SalesLeadId
    FROM pt.case_assignment AS ca
    INNER JOIN @RepairRows AS r ON r.assignment_id = ca.assignment_id
    WHERE ca.assignment_role = @SalesRole AND ca.user_id = r.from_user_id;

    IF @@ROWCOUNT <> @ExpectedStaleCount
        THROW 59531, N'UPDATE row count mismatch.', 1;

    IF (
        SELECT COUNT(*)
        FROM pt.pricing_case AS pc
        INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
        INNER JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
        WHERE ca.user_id = @SalesLeadId
    ) <> @ExpectedProposalCount
        THROW 59532, N'Post-update verification failed: expected 15 Sales assignments on Sales Lead.', 1;

    IF EXISTS (
        SELECT 1 FROM @StaleUsers AS su
        INNER JOIN pt.case_assignment AS ca ON ca.user_id = su.user_id AND ca.assignment_role = @SalesRole
        INNER JOIN pt.pricing_case AS pc ON pc.case_id = ca.case_id
        INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
    )
        THROW 59533, N'Post-update verification failed: stale user_id still present.', 1;

    SELECT N'post_repair_verification' AS section,
           @ExpectedProposalCount AS sales_assignments_expected,
           (
               SELECT COUNT(*)
               FROM pt.pricing_case AS pc
               INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
               INNER JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
               WHERE ca.user_id = @SalesLeadId
           ) AS sales_assignments_on_sales_lead,
           (
               SELECT COUNT(*)
               FROM pt.case_event AS ce
               INNER JOIN @RepairRows AS r ON r.audit_event_id = ce.event_id
           ) AS audit_events_by_event_id;

    SELECT N'audit_event_ids' AS section, r.proposal_number, r.audit_event_id
    FROM @RepairRows AS r
    ORDER BY r.proposal_number;

    IF @Execute = 1
    BEGIN
        COMMIT TRANSACTION;
        PRINT CONCAT(N'Committed ', @ExpectedStaleCount, N' Sales assignment repair(s).');
    END
    ELSE
    BEGIN
        ROLLBACK TRANSACTION;
        PRINT CONCAT(N'Dry-run OK — would update ', @ExpectedStaleCount, N' assignment(s). Set @Execute = 1 to commit.');
    END
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;