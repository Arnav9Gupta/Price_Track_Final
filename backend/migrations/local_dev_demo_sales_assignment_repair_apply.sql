/*
  local_dev_demo_sales_assignment_repair_apply.sql
  CONTROLLED APPLY — remap 15 stale Sales assignments to Sales Lead (dbo.auth_users.id).

  Requires @ConfirmApply = 1.
  Default @Execute = 0 rolls back after verification (non-persistent dry-run).
  Audit: append-only pt.case_event (OperatorDataRepair) — pt.case_event must exist.

  Cursor does not execute this script.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59511, N'This script must run on PriceTrack_Dev only.', 1;

DECLARE @ConfirmApply bit = 0;
DECLARE @Execute bit = 0;
DECLARE @OperatorNote nvarchar(512) = N'Remap stale demo Sales assignments to sales.lead@example.com';
DECLARE @AuditActorUserId uniqueidentifier = N'EC4DB569-7C19-4109-A51F-A2E7EF53334C';
DECLARE @SalesLeadEmail nvarchar(320) = N'sales.lead@example.com';
DECLARE @SalesLeadId uniqueidentifier = N'EC4DB569-7C19-4109-A51F-A2E7EF53334C';
DECLARE @SalesRole nvarchar(64) = N'Sales';
DECLARE @PermDecide nvarchar(96) = N'pricing:approval:decide';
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

IF @ConfirmApply <> 1
    THROW 59512, N'Set @ConfirmApply = 1 after preview guards pass.', 1;

IF OBJECT_ID(N'pt.case_event', N'U') IS NULL
    THROW 59513, N'pt.case_event is required for durable audit trail — aborting.', 1;

DECLARE @DecideSeeded bit = CASE
    WHEN EXISTS (SELECT 1 FROM dbo.access_permission WHERE permission_key = @PermDecide) THEN 1
    ELSE 0
END;

IF NOT EXISTS (
    SELECT 1 FROM dbo.auth_users
    WHERE id = @SalesLeadId AND status = N'active' AND LOWER(email) = LOWER(@SalesLeadEmail)
)
    THROW 59514, N'GUARD FAILED: Active Sales Lead account validation.', 1;

IF NOT EXISTS (
    SELECT 1 FROM dbo.user_roles
    WHERE user_id = @SalesLeadId AND is_active = 1 AND role IN (N'sales', N'sales_lead')
)
    THROW 59515, N'GUARD FAILED: Sales Lead role (sales/sales_lead) required.', 1;

IF @DecideSeeded = 1 AND NOT EXISTS (
    SELECT 1
    FROM dbo.user_roles AS ur
    INNER JOIN dbo.access_role_permission AS rp ON rp.role_key = ur.role AND rp.permission_key = @PermDecide
    WHERE ur.user_id = @SalesLeadId AND ur.is_active = 1
)
    THROW 59516, N'GUARD FAILED: pricing:approval:decide grant required.', 1;

IF NOT EXISTS (
    SELECT 1 FROM dbo.auth_users WHERE id = @AuditActorUserId AND status = N'active'
)
    THROW 59517, N'GUARD FAILED: @AuditActorUserId must be an active dbo.auth_users.id.', 1;

IF (SELECT COUNT(*) FROM pt.pricing_case AS pc INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number) <> @ExpectedProposalCount
    THROW 59518, N'GUARD FAILED: Expected 15 target pricing cases.', 1;

IF EXISTS (
    SELECT pc.proposal_number
    FROM pt.pricing_case AS pc
    INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
    INNER JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
    GROUP BY pc.proposal_number
    HAVING COUNT(*) <> 1
)
    THROW 59519, N'GUARD FAILED: Duplicate or missing Sales assignment on a target case.', 1;

DECLARE @StaleCount int;
SELECT @StaleCount = COUNT(*)
FROM pt.pricing_case AS pc
INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
INNER JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
INNER JOIN @StaleUsers AS su ON su.user_id = ca.user_id;

IF @StaleCount <> @ExpectedStaleCount
    THROW 59520, N'GUARD FAILED: Expected exactly 15 stale Sales rows before apply.', 1;

BEGIN TRY
    BEGIN TRANSACTION;

    DECLARE @RepairRows TABLE (
        proposal_number nvarchar(64) NOT NULL,
        case_id uniqueidentifier NOT NULL,
        assignment_id uniqueidentifier NOT NULL,
        from_user_id uniqueidentifier NOT NULL
    );

    INSERT INTO @RepairRows (proposal_number, case_id, assignment_id, from_user_id)
    SELECT tp.proposal_number, pc.case_id, ca.assignment_id, ca.user_id
    FROM pt.pricing_case AS pc
    INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
    INNER JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
    INNER JOIN @StaleUsers AS su ON su.user_id = ca.user_id;

    IF (SELECT COUNT(*) FROM @RepairRows) <> @ExpectedStaleCount
        THROW 59521, N'Transaction guard: repair row set count mismatch.', 1;

    INSERT INTO pt.case_event (event_id, case_id, actor_user_id, event_type, details_json, occurred_at)
    SELECT
        NEWID(),
        r.case_id,
        @AuditActorUserId,
        N'OperatorDataRepair',
        (
            SELECT
                r.proposal_number AS proposal_number,
                @SalesRole AS assignment_role,
                CAST(r.from_user_id AS nvarchar(36)) AS from_user_id,
                CAST(@SalesLeadId AS nvarchar(36)) AS to_user_id,
                CAST(r.assignment_id AS nvarchar(36)) AS assignment_id,
                N'local_dev_demo_sales_assignment_repair_apply' AS script_name,
                @OperatorNote AS operator_note
            FOR JSON PATH, WITHOUT_ARRAY_WRAPPER
        ),
        SYSUTCDATETIME()
    FROM @RepairRows AS r;

    IF @@ROWCOUNT <> @ExpectedStaleCount
        THROW 59522, N'Audit insert row count mismatch.', 1;

    UPDATE ca
    SET ca.user_id = @SalesLeadId
    FROM pt.case_assignment AS ca
    INNER JOIN @RepairRows AS r ON r.assignment_id = ca.assignment_id
    WHERE ca.assignment_role = @SalesRole AND ca.user_id = r.from_user_id;

    IF @@ROWCOUNT <> @ExpectedStaleCount
        THROW 59523, N'UPDATE row count mismatch.', 1;

    IF EXISTS (
        SELECT 1
        FROM pt.pricing_case AS pc
        INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
        INNER JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
        WHERE ca.user_id <> @SalesLeadId
    )
        THROW 59524, N'Post-update verification failed: not all target Sales assignments point to Sales Lead.', 1;

    IF EXISTS (
        SELECT 1 FROM @StaleUsers AS su
        INNER JOIN pt.case_assignment AS ca ON ca.user_id = su.user_id AND ca.assignment_role = @SalesRole
        INNER JOIN pt.pricing_case AS pc ON pc.case_id = ca.case_id
        INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
    )
        THROW 59525, N'Post-update verification failed: stale user_id still present on target cases.', 1;

    SELECT N'post_repair_verification' AS section,
           COUNT(*) AS sales_assignments_on_target_cases,
           SUM(CASE WHEN ca.user_id = @SalesLeadId THEN 1 ELSE 0 END) AS rows_pointing_to_sales_lead,
           (SELECT COUNT(*) FROM pt.case_event AS ce
            INNER JOIN @RepairRows AS r ON r.case_id = ce.case_id
            WHERE ce.event_type = N'OperatorDataRepair'
              AND ce.occurred_at >= DATEADD(minute, -5, SYSUTCDATETIME())) AS recent_audit_events_approx
    FROM pt.pricing_case AS pc
    INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
    INNER JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole;

    IF @Execute = 1
    BEGIN
        COMMIT TRANSACTION;
        PRINT CONCAT(N'Committed ', @ExpectedStaleCount, N' Sales assignment repair(s) with pt.case_event audit.');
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