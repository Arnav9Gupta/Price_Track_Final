/*
  local_dev_pt5a_pending_approval_repair_apply.sql
  CONTROLLED APPLY — PT5A-2026-0001 pending V2 reviewer + replacement in-app notification.

  Requires @ConfirmApply = 1. Default @Execute = 0 rolls back after in-txn verification.

  Notification contract aligned with NotificationRepository:
    - One pt.notification_event per recipient (dedupe_key includes recipient user id)
    - pt.notification_recipient.channel mandatory; status Sent for InApp
    - pt.notification_attempt when table present (status Recorded)

  Does not modify the incorrect Sent recipient row or its attempts.
  Does not touch unrelated Email/Queued notifications.

  Cursor does not execute this script.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59541, N'This script must run on PriceTrack_Dev only.', 1;

DECLARE @ConfirmApply bit = 0;
DECLARE @Execute bit = 0;
DECLARE @ProposedCaseStatus nvarchar(128) = N'Awaiting Sales Lead Approval';

DECLARE @Proposal nvarchar(64) = N'PT5A-2026-0001';
DECLARE @CaseId uniqueidentifier = N'E44070B4-C7CD-51A9-BE17-F01816D3C9DA';
DECLARE @VersionId uniqueidentifier = N'26D8791C-034E-4EA8-A71F-8C7E30D29E47';
DECLARE @RequestId uniqueidentifier = N'7DF51AF1-9A50-406D-86B9-32435B3CB65A';
DECLARE @StepId uniqueidentifier = N'074AAC1D-69B9-445E-9823-DCE24CB361B6';
DECLARE @WrongReviewerUserId uniqueidentifier = N'A9F2BFE4-AB67-5F2F-A389-7ECE94A8D61B';
DECLARE @WrongRecipientRecordId uniqueidentifier = N'A1114ABA-4A23-4677-BCC4-4088FF7BFDEE';
DECLARE @SourceNotificationEventId uniqueidentifier = N'EDBFD5D2-6BA4-4E23-B850-FA85A5707CDA';
DECLARE @SalesLeadId uniqueidentifier = N'EC4DB569-7C19-4109-A51F-A2E7EF53334C';
DECLARE @SalesLeadEmail nvarchar(320) = N'sales.lead@example.com';
DECLARE @SalesRole nvarchar(64) = N'Sales';
DECLARE @PermDecide nvarchar(96) = N'pricing:approval:decide';
DECLARE @AuditActorUserId uniqueidentifier = N'EC4DB569-7C19-4109-A51F-A2E7EF53334C';
DECLARE @OperatorNote nvarchar(512) = N'PT5A-2026-0001 pending V2 approval reviewer + in-app notification repair';

DECLARE @ReplacementDedupeKey nvarchar(256) =
    N'awp|r:7DF51AF1-9A50-406D-86B9-32435B3CB65A|t:awaiting_sales_lead|u:EC4DB569-7C19-4109-A51F-A2E7EF53334C';
DECLARE @InAppChannel nvarchar(32) = N'InApp';
DECLARE @InAppStatus nvarchar(32) = N'Sent';

IF @ConfirmApply <> 1
    THROW 59542, N'Set @ConfirmApply = 1 after preview.', 1;

IF @ProposedCaseStatus IS NULL OR LTRIM(RTRIM(@ProposedCaseStatus)) = N''
    THROW 59543, N'Set @ProposedCaseStatus from preview (pricing_case_check_constraints).', 1;

IF OBJECT_ID(N'pt.case_event', N'U') IS NULL
    THROW 59544, N'pt.case_event required for audited repair trail.', 1;

DECLARE @DecideSeeded bit = CASE WHEN EXISTS (SELECT 1 FROM dbo.access_permission WHERE permission_key = @PermDecide) THEN 1 ELSE 0 END;

/* --- Pre-transaction guards (repeat preview) --- */
IF NOT EXISTS (SELECT 1 FROM pt.pricing_case WHERE case_id = @CaseId AND proposal_number = @Proposal)
    THROW 59545, N'GUARD FAILED: case_id / proposal_number.', 1;

IF NOT EXISTS (
    SELECT 1 FROM pt.pricing_version
    WHERE version_id = @VersionId AND case_id = @CaseId AND version_number = 2 AND version_status = N'Submitted'
)
    THROW 59546, N'GUARD FAILED: V2 must be Submitted on target case.', 1;

IF NOT EXISTS (
    SELECT 1 FROM pt.approval_request
    WHERE approval_request_id = @RequestId AND version_id = @VersionId AND status = N'Pending'
)
    THROW 59547, N'GUARD FAILED: approval_request pending on V2.', 1;

IF NOT EXISTS (
    SELECT 1 FROM pt.approval_step
    WHERE step_id = @StepId AND approval_request_id = @RequestId AND status = N'Pending'
      AND reviewer_role_key = N'sales_lead' AND reviewer_user_id = @WrongReviewerUserId
)
    THROW 59548, N'GUARD FAILED: pending sales_lead step / reviewer mismatch.', 1;

IF NOT EXISTS (
    SELECT 1 FROM dbo.auth_users WHERE id = @SalesLeadId AND status = N'active' AND LOWER(email) = LOWER(@SalesLeadEmail)
)
    THROW 59549, N'GUARD FAILED: Sales Lead auth account.', 1;

IF NOT EXISTS (
    SELECT 1 FROM dbo.user_roles WHERE user_id = @SalesLeadId AND is_active = 1 AND role IN (N'sales', N'sales_lead')
)
    THROW 59550, N'GUARD FAILED: Sales Lead requires sales/sales_lead role.', 1;

IF @DecideSeeded = 1 AND NOT EXISTS (
    SELECT 1
    FROM dbo.user_roles AS ur
    INNER JOIN dbo.access_role_permission AS rp ON rp.role_key = ur.role AND rp.permission_key = @PermDecide
    WHERE ur.user_id = @SalesLeadId AND ur.is_active = 1
)
    THROW 59551, N'GUARD FAILED: pricing:approval:decide grant.', 1;

IF NOT EXISTS (
    SELECT 1 FROM pt.case_assignment WHERE case_id = @CaseId AND assignment_role = @SalesRole AND user_id = @SalesLeadId
)
    THROW 59552, N'GUARD FAILED: Sales case_assignment must already point to Sales Lead — run sales assignment repair first.', 1;

IF NOT EXISTS (
    SELECT 1 FROM pt.notification_recipient AS nr
    WHERE nr.notification_recipient_id = @WrongRecipientRecordId
      AND nr.recipient_user_id = @WrongReviewerUserId
      AND nr.notification_event_id = @SourceNotificationEventId
      AND nr.channel = @InAppChannel AND nr.status = @InAppStatus
)
    THROW 59553, N'GUARD FAILED: source notification_recipient identity mismatch.', 1;

IF NOT EXISTS (
    SELECT 1 FROM pt.notification_event AS ne
    WHERE ne.notification_event_id = @SourceNotificationEventId
      AND ne.case_id = @CaseId AND ne.version_id = @VersionId
      AND ne.event_type = N'ApprovalWorkflowProgress'
)
    THROW 59554, N'GUARD FAILED: source notification_event identity mismatch.', 1;

IF EXISTS (
    SELECT 1 FROM pt.approval_request AS ar
    INNER JOIN pt.pricing_version AS pv ON pv.version_id = ar.version_id
    WHERE pv.case_id = @CaseId AND ar.status = N'Pending' AND ar.approval_request_id <> @RequestId
)
    THROW 59555, N'GUARD FAILED: another pending approval_request exists on this case.', 1;

DECLARE @ApprovalSubmittedEventId uniqueidentifier;
SELECT @ApprovalSubmittedEventId = ce.event_id
FROM pt.case_event AS ce
WHERE ce.case_id = @CaseId
  AND ce.event_type = N'ApprovalSubmitted'
  AND ISJSON(ce.details_json) = 1
  AND LOWER(JSON_VALUE(ce.details_json, N'$.approval_request_id')) = LOWER(CAST(@RequestId AS nvarchar(36)));

IF @ApprovalSubmittedEventId IS NULL
    THROW 59556, N'GUARD FAILED: ApprovalSubmitted case_event for this approval_request_id not found.', 1;

DECLARE @RouteSnapshot nvarchar(max);
SELECT @RouteSnapshot = ar.route_snapshot FROM pt.approval_request AS ar WHERE ar.approval_request_id = @RequestId;

BEGIN TRY
    BEGIN TRANSACTION;

    UPDATE pt.approval_step
    SET reviewer_user_id = @SalesLeadId
    WHERE step_id = @StepId
      AND approval_request_id = @RequestId
      AND status = N'Pending'
      AND reviewer_role_key = N'sales_lead'
      AND reviewer_user_id = @WrongReviewerUserId;

    IF @@ROWCOUNT <> 1
        THROW 59557, N'approval_step update must affect exactly one row.', 1;

    IF @RouteSnapshot IS NOT NULL
       AND @RouteSnapshot LIKE N'%' + CAST(@WrongReviewerUserId AS nvarchar(36)) + N'%'
    BEGIN
        UPDATE pt.approval_request
        SET route_snapshot = REPLACE(
            route_snapshot,
            CAST(@WrongReviewerUserId AS nvarchar(36)),
            CAST(@SalesLeadId AS nvarchar(36))
        )
        WHERE approval_request_id = @RequestId
          AND route_snapshot LIKE N'%' + CAST(@WrongReviewerUserId AS nvarchar(36)) + N'%';

        IF @@ROWCOUNT <> 1
            THROW 59558, N'route_snapshot reviewer metadata update failed.', 1;
    END;

    DECLARE @CurrentCaseStatus nvarchar(128);
    SELECT @CurrentCaseStatus = pc.case_status FROM pt.pricing_case AS pc WHERE pc.case_id = @CaseId;

    IF @CurrentCaseStatus = N'Draft'
    BEGIN
        UPDATE pt.pricing_case
        SET case_status = @ProposedCaseStatus
        WHERE case_id = @CaseId AND case_status = N'Draft';

        IF @@ROWCOUNT <> 1
            THROW 59559, N'case_status update from Draft failed (check CHECK constraint / @ProposedCaseStatus).', 1;
    END
    ELSE IF @CurrentCaseStatus <> @ProposedCaseStatus
        THROW 59560, N'case_status not Draft and not aligned to @ProposedCaseStatus — resolve manually before apply.';

  /* Append-only ApprovalSubmitted version link (do not UPDATE historical ApprovalSubmitted row) */
    INSERT INTO pt.case_event (event_id, case_id, actor_user_id, event_type, details_json, occurred_at)
    VALUES (
        NEWID(),
        @CaseId,
        @AuditActorUserId,
        N'OperatorDataRepair',
        (
            SELECT
                N'ApprovalSubmittedVersionLinked' AS repair_kind,
                CAST(@ApprovalSubmittedEventId AS nvarchar(36)) AS target_event_id,
                CAST(@VersionId AS nvarchar(36)) AS version_id,
                CAST(@RequestId AS nvarchar(36)) AS approval_request_id,
                N'append_only_version_link' AS strategy,
                @OperatorNote AS operator_note
            FOR JSON PATH, WITHOUT_ARRAY_WRAPPER
        ),
        SYSUTCDATETIME()
    );

    IF COL_LENGTH(N'pt.case_event', N'version_id') IS NOT NULL
    BEGIN
        INSERT INTO pt.case_event (event_id, case_id, version_id, actor_user_id, event_type, details_json, occurred_at)
        VALUES (
            NEWID(),
            @CaseId,
            @VersionId,
            @AuditActorUserId,
            N'ApprovalSubmittedVersionLinked',
            (
                SELECT
                    CAST(@ApprovalSubmittedEventId AS nvarchar(36)) AS corrects_event_id,
                    CAST(@RequestId AS nvarchar(36)) AS approval_request_id,
                    @OperatorNote AS operator_note
                FOR JSON PATH, WITHOUT_ARRAY_WRAPPER
            ),
            SYSUTCDATETIME()
        );
    END;

    DECLARE @NewNotificationEventId uniqueidentifier;
    DECLARE @NewRecipientId uniqueidentifier;
    DECLARE @Ts datetime2 = SYSUTCDATETIME();

    IF NOT EXISTS (SELECT 1 FROM pt.notification_event WHERE dedupe_key = @ReplacementDedupeKey)
    BEGIN
        SET @NewNotificationEventId = NEWID();
        INSERT INTO pt.notification_event (
            notification_event_id, case_id, version_id, event_type, dedupe_key, created_at
        )
        VALUES (
            @NewNotificationEventId,
            @CaseId,
            @VersionId,
            N'ApprovalWorkflowProgress',
            @ReplacementDedupeKey,
            @Ts
        );

        SET @NewRecipientId = NEWID();
        INSERT INTO pt.notification_recipient (
            notification_recipient_id,
            notification_event_id,
            recipient_user_id,
            channel,
            status,
            sent_at,
            read_at
        )
        VALUES (
            @NewRecipientId,
            @NewNotificationEventId,
            @SalesLeadId,
            @InAppChannel,
            @InAppStatus,
            @Ts,
            NULL
        );

        IF OBJECT_ID(N'pt.notification_attempt', N'U') IS NOT NULL
        BEGIN
            INSERT INTO pt.notification_attempt (
                attempt_id, notification_recipient_id, attempt_number, status, error_summary, attempted_at
            )
            VALUES (NEWID(), @NewRecipientId, 1, N'Recorded', N'in_app_only', @Ts);
        END
    END
    ELSE
    BEGIN
        SELECT @NewNotificationEventId = ne.notification_event_id
        FROM pt.notification_event AS ne
        WHERE ne.dedupe_key = @ReplacementDedupeKey;

        SELECT @NewRecipientId = nr.notification_recipient_id
        FROM pt.notification_recipient AS nr
        WHERE nr.notification_event_id = @NewNotificationEventId
          AND nr.recipient_user_id = @SalesLeadId
          AND nr.channel = @InAppChannel;

        IF @NewRecipientId IS NULL
            THROW 59561, N'dedupe_key exists but Sales Lead InApp recipient missing — manual review required.', 1;
    END;

    IF NOT EXISTS (
        SELECT 1
        FROM pt.notification_recipient AS nr
        INNER JOIN pt.notification_event AS ne ON ne.notification_event_id = nr.notification_event_id
        WHERE ne.dedupe_key = @ReplacementDedupeKey
          AND nr.recipient_user_id = @SalesLeadId
          AND nr.channel = @InAppChannel
          AND nr.status = @InAppStatus
          AND nr.read_at IS NULL
    )
        THROW 59562, N'Post-insert verification failed: Sales Lead unread InApp Sent notification.', 1;

    IF (
        SELECT COUNT(*)
        FROM pt.notification_recipient AS nr
        INNER JOIN pt.notification_event AS ne ON ne.notification_event_id = nr.notification_event_id
        WHERE ne.dedupe_key = @ReplacementDedupeKey
          AND nr.recipient_user_id = @SalesLeadId
          AND nr.channel = @InAppChannel
          AND nr.status = @InAppStatus
    ) <> 1
        THROW 59563, N'Post-insert verification failed: expected exactly one Sales Lead replacement notification.', 1;

    IF EXISTS (
        SELECT 1 FROM pt.notification_recipient AS nr WHERE nr.notification_recipient_id = @WrongRecipientRecordId AND nr.recipient_user_id <> @WrongReviewerUserId
    )
        THROW 59564, N'Source wrong recipient row mutated unexpectedly.', 1;

    IF NOT EXISTS (
        SELECT 1 FROM pt.approval_step
        WHERE step_id = @StepId AND reviewer_user_id = @SalesLeadId AND status = N'Pending'
    )
        THROW 59565, N'Post-update verification failed: step not assigned to Sales Lead.', 1;

    IF NOT EXISTS (SELECT 1 FROM pt.version_financial_result AS vfr WHERE vfr.version_id = @VersionId)
        THROW 59566, N'Financial guard: V2 version_financial_result row missing.', 1;

    IF EXISTS (SELECT 1 FROM pt.pricing_version WHERE case_id = @CaseId AND version_number = 3)
        THROW 59567, N'GUARD FAILED: V3 must not exist.', 1;

    SELECT N'pre_commit_verification' AS section,
           (SELECT case_status FROM pt.pricing_case WHERE case_id = @CaseId) AS case_status,
           (SELECT reviewer_user_id FROM pt.approval_step WHERE step_id = @StepId) AS step_reviewer_user_id,
           (SELECT COUNT(*) FROM pt.approval_request WHERE version_id = @VersionId AND status = N'Pending') AS pending_requests_on_v2,
           @NewNotificationEventId AS replacement_notification_event_id,
           @NewRecipientId AS replacement_notification_recipient_id;

    IF @Execute = 1
    BEGIN
        COMMIT TRANSACTION;
        PRINT N'PT5A pending approval repair committed.';
    END
    ELSE
    BEGIN
        ROLLBACK TRANSACTION;
        PRINT N'Dry-run OK — all in-transaction verification passed. Set @Execute = 1 to commit.';
    END
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;