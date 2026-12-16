/*
  local_dev_pt5a_pending_approval_repair_apply.sql
  CONTROLLED APPLY — PT5A-2026-0001 pending V2 reviewer + replacement in-app notification.

  Configure @RepairOperatorUserId (active admin repair operator — NOT Sales Lead).

  route_snapshot is inspected only; NOT modified (authorization uses approval_step.reviewer_user_id).
  ApprovalSubmittedVersionLinked events are audit-only; Review & History API does not remap version_id on ApprovalSubmitted rows.

  Cursor does not execute this script.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59541, N'This script must run on PriceTrack_Dev only.', 1;

DECLARE @ConfirmApply bit = 0;
DECLARE @Execute bit = 0;
DECLARE @RepairOperatorUserId uniqueidentifier = NULL;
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
DECLARE @PermAdminWrite nvarchar(96) = N'pricing:admin:write';
DECLARE @OperatorNote nvarchar(512) = N'PT5A-2026-0001 pending V2 approval reviewer + in-app notification repair';

DECLARE @ReplacementDedupeKey nvarchar(256) =
    N'awp|r:7DF51AF1-9A50-406D-86B9-32435B3CB65A|t:awaiting_sales_lead|u:EC4DB569-7C19-4109-A51F-A2E7EF53334C';
DECLARE @InAppChannel nvarchar(32) = N'InApp';
DECLARE @InAppStatus nvarchar(32) = N'Sent';

/* --- Schema preflight --- */
DECLARE @ReqObjects TABLE (obj sysname NOT NULL PRIMARY KEY);
INSERT INTO @ReqObjects (obj) VALUES
    (N'pt.pricing_case'), (N'pt.pricing_version'), (N'pt.version_financial_result'),
    (N'pt.approval_request'), (N'pt.approval_step'),
    (N'pt.notification_event'), (N'pt.notification_recipient'), (N'pt.notification_attempt'),
    (N'pt.case_event'), (N'pt.case_assignment'),
    (N'dbo.auth_users'), (N'dbo.user_roles'), (N'dbo.access_role'),
    (N'dbo.access_permission'), (N'dbo.access_role_permission');

IF EXISTS (SELECT 1 FROM @ReqObjects AS o WHERE OBJECT_ID(o.obj, N'U') IS NULL)
    THROW 59530, N'Schema preflight failed — mandatory table missing.', 1;

DECLARE @ReqColumns TABLE (table_name sysname NOT NULL, column_name sysname NOT NULL, PRIMARY KEY (table_name, column_name));
INSERT INTO @ReqColumns (table_name, column_name) VALUES
    (N'pt.notification_event', N'notification_event_id'), (N'pt.notification_event', N'case_id'),
    (N'pt.notification_event', N'version_id'), (N'pt.notification_event', N'event_type'),
    (N'pt.notification_event', N'dedupe_key'), (N'pt.notification_event', N'created_at'),
    (N'pt.notification_recipient', N'notification_recipient_id'),
    (N'pt.notification_recipient', N'notification_event_id'),
    (N'pt.notification_recipient', N'recipient_user_id'),
    (N'pt.notification_recipient', N'channel'), (N'pt.notification_recipient', N'status'),
    (N'pt.notification_recipient', N'sent_at'), (N'pt.notification_recipient', N'read_at'),
    (N'pt.notification_attempt', N'attempt_id'),
    (N'pt.notification_attempt', N'notification_recipient_id'),
    (N'pt.notification_attempt', N'attempt_number'), (N'pt.notification_attempt', N'status'),
    (N'pt.notification_attempt', N'error_summary'), (N'pt.notification_attempt', N'attempted_at'),
    (N'pt.version_financial_result', N'version_id'),
    (N'pt.version_financial_result', N'onshore_cost'), (N'pt.version_financial_result', N'offshore_cost'),
    (N'pt.version_financial_result', N'bench_cost'), (N'pt.version_financial_result', N'additional_cost'),
    (N'pt.version_financial_result', N'ip_product_cost'), (N'pt.version_financial_result', N'ip_product_revenue'),
    (N'pt.version_financial_result', N'total_revenue'), (N'pt.version_financial_result', N'total_cost'),
    (N'pt.version_financial_result', N'cm_pct'),
    (N'pt.version_financial_result', N'projected_onshore_gm_pct'),
    (N'pt.version_financial_result', N'projected_offshore_gm_pct'),
    (N'pt.version_financial_result', N'total_projected_gm_pct'),
    (N'pt.version_financial_result', N'calculator_revision'), (N'pt.version_financial_result', N'calculated_at'),
    (N'pt.case_event', N'event_id'), (N'pt.case_event', N'case_id'),
    (N'pt.case_event', N'actor_user_id'), (N'pt.case_event', N'event_type'),
    (N'pt.case_event', N'details_json'), (N'pt.case_event', N'occurred_at'),
    (N'dbo.access_role', N'role_key'), (N'dbo.access_role', N'is_active');

IF EXISTS (
    SELECT 1 FROM @ReqColumns AS rc
    LEFT JOIN sys.columns AS c ON c.object_id = OBJECT_ID(rc.table_name) AND c.name = rc.column_name
    WHERE c.column_id IS NULL
)
    THROW 59530, N'Schema preflight failed — mandatory column missing.', 1;

IF @ConfirmApply <> 1
    THROW 59542, N'Set @ConfirmApply = 1 after preview.', 1;

IF @RepairOperatorUserId IS NULL
    THROW 59543, N'Set @RepairOperatorUserId to an active authorized repair operator dbo.auth_users.id.', 1;

IF @RepairOperatorUserId = @SalesLeadId
    THROW 59543, N'@RepairOperatorUserId must not be the Sales Lead account.', 1;

IF @ProposedCaseStatus IS NULL OR LTRIM(RTRIM(@ProposedCaseStatus)) = N''
    THROW 59544, N'Set @ProposedCaseStatus from preview (pricing_case_check_constraints).', 1;

DECLARE @DecideSeeded bit = CASE WHEN EXISTS (SELECT 1 FROM dbo.access_permission WHERE permission_key = @PermDecide) THEN 1 ELSE 0 END;
DECLARE @AdminWriteSeeded bit = CASE WHEN EXISTS (SELECT 1 FROM dbo.access_permission WHERE permission_key = @PermAdminWrite) THEN 1 ELSE 0 END;

/* --- Pre-transaction guards --- */
IF NOT EXISTS (SELECT 1 FROM dbo.auth_users WHERE id = @RepairOperatorUserId AND status = N'active')
    THROW 59545, N'GUARD FAILED: Repair operator inactive.', 1;

IF NOT EXISTS (
    SELECT 1
    FROM dbo.user_roles AS ur
    INNER JOIN dbo.access_role AS ar ON ar.role_key = ur.role AND ar.is_active = 1
    WHERE ur.user_id = @RepairOperatorUserId AND ur.is_active = 1 AND ur.role = N'admin'
)
    THROW 59546, N'GUARD FAILED: Repair operator admin role.', 1;

IF @AdminWriteSeeded = 1 AND NOT EXISTS (
    SELECT 1
    FROM dbo.user_roles AS ur
    INNER JOIN dbo.access_role AS ar ON ar.role_key = ur.role AND ar.is_active = 1
    INNER JOIN dbo.access_role_permission AS rp ON rp.role_key = ar.role_key AND rp.permission_key = @PermAdminWrite
    WHERE ur.user_id = @RepairOperatorUserId AND ur.is_active = 1
)
    THROW 59547, N'GUARD FAILED: Repair operator pricing:admin:write grant.', 1;

IF NOT EXISTS (SELECT 1 FROM pt.pricing_case WHERE case_id = @CaseId AND proposal_number = @Proposal)
    THROW 59548, N'GUARD FAILED: case_id / proposal_number.', 1;

IF NOT EXISTS (
    SELECT 1 FROM pt.pricing_version
    WHERE version_id = @VersionId AND case_id = @CaseId AND version_number = 2 AND version_status = N'Submitted'
)
    THROW 59549, N'GUARD FAILED: V2 Submitted.', 1;

IF NOT EXISTS (
    SELECT 1 FROM pt.approval_request
    WHERE approval_request_id = @RequestId AND version_id = @VersionId AND status = N'Pending'
)
    THROW 59550, N'GUARD FAILED: pending approval_request on V2.', 1;

IF NOT EXISTS (
    SELECT 1 FROM pt.approval_step
    WHERE step_id = @StepId AND approval_request_id = @RequestId AND status = N'Pending'
      AND reviewer_role_key = N'sales_lead' AND reviewer_user_id = @WrongReviewerUserId
)
    THROW 59551, N'GUARD FAILED: pending sales_lead step.', 1;

IF NOT EXISTS (
    SELECT 1 FROM dbo.auth_users WHERE id = @SalesLeadId AND status = N'active' AND LOWER(email) = LOWER(@SalesLeadEmail)
)
    THROW 59552, N'GUARD FAILED: Sales Lead auth.', 1;

IF NOT EXISTS (
    SELECT 1
    FROM dbo.user_roles AS ur
    INNER JOIN dbo.access_role AS ar ON ar.role_key = ur.role AND ar.is_active = 1
    WHERE ur.user_id = @SalesLeadId AND ur.is_active = 1 AND ur.role IN (N'sales', N'sales_lead')
)
    THROW 59553, N'GUARD FAILED: Sales Lead role.', 1;

IF @DecideSeeded = 1 AND NOT EXISTS (
    SELECT 1
    FROM dbo.user_roles AS ur
    INNER JOIN dbo.access_role AS ar ON ar.role_key = ur.role AND ar.is_active = 1
    INNER JOIN dbo.access_role_permission AS rp ON rp.role_key = ar.role_key AND rp.permission_key = @PermDecide
    WHERE ur.user_id = @SalesLeadId AND ur.is_active = 1
)
    THROW 59554, N'GUARD FAILED: Sales Lead decide grant.', 1;

IF NOT EXISTS (
    SELECT 1 FROM pt.case_assignment WHERE case_id = @CaseId AND assignment_role = @SalesRole AND user_id = @SalesLeadId
)
    THROW 59555, N'GUARD FAILED: Sales assignment must point to Sales Lead — run sales repair first.', 1;

IF NOT EXISTS (
    SELECT 1 FROM pt.notification_recipient AS nr
    WHERE nr.notification_recipient_id = @WrongRecipientRecordId
      AND nr.recipient_user_id = @WrongReviewerUserId
      AND nr.notification_event_id = @SourceNotificationEventId
      AND nr.channel = @InAppChannel AND nr.status = @InAppStatus
)
    THROW 59556, N'GUARD FAILED: source notification_recipient.', 1;

IF NOT EXISTS (
    SELECT 1 FROM pt.notification_event AS ne
    WHERE ne.notification_event_id = @SourceNotificationEventId
      AND ne.case_id = @CaseId AND ne.version_id = @VersionId
      AND ne.event_type = N'ApprovalWorkflowProgress'
)
    THROW 59557, N'GUARD FAILED: source notification_event.', 1;

IF EXISTS (
    SELECT 1 FROM pt.approval_request AS ar
    INNER JOIN pt.pricing_version AS pv ON pv.version_id = ar.version_id
    WHERE pv.case_id = @CaseId AND ar.status = N'Pending' AND ar.approval_request_id <> @RequestId
)
    THROW 59558, N'GUARD FAILED: conflicting pending approval_request.', 1;

DECLARE @ApprovalSubmittedEventId uniqueidentifier;
SELECT @ApprovalSubmittedEventId = ce.event_id
FROM pt.case_event AS ce
WHERE ce.case_id = @CaseId
  AND ce.event_type = N'ApprovalSubmitted'
  AND ISJSON(ce.details_json) = 1
  AND LOWER(JSON_VALUE(ce.details_json, N'$.approval_request_id')) = LOWER(CAST(@RequestId AS nvarchar(36)));

IF @ApprovalSubmittedEventId IS NULL
    THROW 59559, N'GUARD FAILED: ApprovalSubmitted case_event not found for request_id.', 1;

IF (SELECT COUNT(*) FROM pt.version_financial_result AS vfr WHERE vfr.version_id = @VersionId) <> 1
    THROW 59560, N'GUARD FAILED: expected exactly one version_financial_result row for V2.', 1;

DECLARE @WrongRecipientUserIdSnapshot uniqueidentifier;
DECLARE @WrongRecipientStatusSnapshot nvarchar(32);
DECLARE @WrongRecipientSentAtSnapshot datetime2;
DECLARE @WrongRecipientChannelSnapshot nvarchar(32);
SELECT
    @WrongRecipientUserIdSnapshot = nr.recipient_user_id,
    @WrongRecipientStatusSnapshot = nr.status,
    @WrongRecipientSentAtSnapshot = nr.sent_at,
    @WrongRecipientChannelSnapshot = nr.channel
FROM pt.notification_recipient AS nr
WHERE nr.notification_recipient_id = @WrongRecipientRecordId;

DECLARE @HistEmailQueuedCount bigint;
SELECT @HistEmailQueuedCount = COUNT_BIG(*)
FROM pt.notification_recipient AS nr
WHERE nr.channel = N'Email' AND nr.status IN (N'Queued', N'Sent', N'Failed', N'Retry Pending');

DECLARE @OperatorRepairEventId uniqueidentifier = NEWID();
DECLARE @VersionLinkedEventId uniqueidentifier = NULL;
IF COL_LENGTH(N'pt.case_event', N'version_id') IS NOT NULL
    SET @VersionLinkedEventId = NEWID();

BEGIN TRY
    BEGIN TRANSACTION;

    DECLARE @VfrBaseline TABLE (
        version_id uniqueidentifier NOT NULL PRIMARY KEY,
        onshore_cost decimal(19, 4) NULL,
        offshore_cost decimal(19, 4) NULL,
        bench_cost decimal(19, 4) NULL,
        additional_cost decimal(19, 4) NULL,
        ip_product_cost decimal(19, 4) NULL,
        ip_product_revenue decimal(19, 4) NULL,
        total_cost decimal(19, 4) NULL,
        total_revenue decimal(19, 4) NULL,
        cm_pct decimal(11, 6) NULL,
        projected_onshore_gm_pct decimal(11, 6) NULL,
        projected_offshore_gm_pct decimal(11, 6) NULL,
        total_projected_gm_pct decimal(11, 6) NULL,
        calculator_revision nvarchar(64) NULL,
        calculated_at datetime2 NULL
    );

    INSERT INTO @VfrBaseline (
        version_id,
        onshore_cost,
        offshore_cost,
        bench_cost,
        additional_cost,
        ip_product_cost,
        ip_product_revenue,
        total_cost,
        total_revenue,
        cm_pct,
        projected_onshore_gm_pct,
        projected_offshore_gm_pct,
        total_projected_gm_pct,
        calculator_revision,
        calculated_at
    )
    SELECT
        vfr.version_id,
        vfr.onshore_cost,
        vfr.offshore_cost,
        vfr.bench_cost,
        vfr.additional_cost,
        vfr.ip_product_cost,
        vfr.ip_product_revenue,
        vfr.total_cost,
        vfr.total_revenue,
        vfr.cm_pct,
        vfr.projected_onshore_gm_pct,
        vfr.projected_offshore_gm_pct,
        vfr.total_projected_gm_pct,
        vfr.calculator_revision,
        vfr.calculated_at
    FROM pt.version_financial_result AS vfr WITH (UPDLOCK, HOLDLOCK)
    WHERE vfr.version_id = @VersionId;

    IF @@ROWCOUNT <> 1
        THROW 59560, N'TXN GUARD FAILED: exactly one version_financial_result row required for V2.', 1;

    IF NOT EXISTS (
        SELECT 1 FROM pt.approval_step WITH (UPDLOCK, ROWLOCK)
        WHERE step_id = @StepId AND approval_request_id = @RequestId AND status = N'Pending'
          AND reviewer_role_key = N'sales_lead' AND reviewer_user_id = @WrongReviewerUserId
    )
        THROW 59561, N'TXN GUARD FAILED: approval_step no longer matches pending/wrong reviewer.', 1;

    IF NOT EXISTS (
        SELECT 1 FROM pt.approval_request WITH (UPDLOCK, ROWLOCK)
        WHERE approval_request_id = @RequestId AND version_id = @VersionId AND status = N'Pending'
    )
        THROW 59562, N'TXN GUARD FAILED: approval_request state changed.', 1;

    IF NOT EXISTS (SELECT 1 FROM dbo.auth_users WHERE id = @SalesLeadId AND status = N'active')
        THROW 59563, N'TXN GUARD FAILED: Sales Lead inactive.', 1;

    UPDATE pt.approval_step
    SET reviewer_user_id = @SalesLeadId
    WHERE step_id = @StepId
      AND approval_request_id = @RequestId
      AND status = N'Pending'
      AND reviewer_role_key = N'sales_lead'
      AND reviewer_user_id = @WrongReviewerUserId;

    IF @@ROWCOUNT <> 1
        THROW 59564, N'approval_step update must affect exactly one row.', 1;

    DECLARE @CurrentCaseStatus nvarchar(128);
    SELECT @CurrentCaseStatus = pc.case_status FROM pt.pricing_case AS pc WITH (UPDLOCK, ROWLOCK) WHERE pc.case_id = @CaseId;

    IF @CurrentCaseStatus = N'Draft'
    BEGIN
        UPDATE pt.pricing_case
        SET case_status = @ProposedCaseStatus
        WHERE case_id = @CaseId AND case_status = N'Draft';

        IF @@ROWCOUNT <> 1
            THROW 59565, N'case_status update from Draft failed (CHECK constraint / @ProposedCaseStatus).', 1;
    END
    ELSE IF @CurrentCaseStatus <> @ProposedCaseStatus
        THROW 59566, N'case_status not Draft and not aligned to @ProposedCaseStatus - resolve manually before apply.', 1;

    INSERT INTO pt.case_event (event_id, case_id, actor_user_id, event_type, details_json, occurred_at)
    VALUES (
        @OperatorRepairEventId,
        @CaseId,
        @RepairOperatorUserId,
        N'OperatorDataRepair',
        (
            SELECT
                N'ApprovalSubmittedVersionLinked' AS repair_kind,
                CAST(@ApprovalSubmittedEventId AS nvarchar(36)) AS target_event_id,
                CAST(@VersionId AS nvarchar(36)) AS version_id,
                CAST(@RequestId AS nvarchar(36)) AS approval_request_id,
                N'append_only_audit_not_read_api_version_fk' AS history_note,
                @OperatorNote AS operator_note
            FOR JSON PATH, WITHOUT_ARRAY_WRAPPER
        ),
        SYSUTCDATETIME()
    );

    IF @VersionLinkedEventId IS NOT NULL
    BEGIN
        INSERT INTO pt.case_event (event_id, case_id, version_id, actor_user_id, event_type, details_json, occurred_at)
        VALUES (
            @VersionLinkedEventId,
            @CaseId,
            @VersionId,
            @RepairOperatorUserId,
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
    END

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
            @NewNotificationEventId, @CaseId, @VersionId, N'ApprovalWorkflowProgress', @ReplacementDedupeKey, @Ts
        );

        SET @NewRecipientId = NEWID();
        INSERT INTO pt.notification_recipient (
            notification_recipient_id, notification_event_id, recipient_user_id,
            channel, status, sent_at, read_at
        )
        VALUES (
            @NewRecipientId, @NewNotificationEventId, @SalesLeadId, @InAppChannel, @InAppStatus, @Ts, NULL
        );

        INSERT INTO pt.notification_attempt (
            attempt_id, notification_recipient_id, attempt_number, status, error_summary, attempted_at
        )
        VALUES (NEWID(), @NewRecipientId, 1, N'Recorded', N'in_app_only', @Ts);
    END
    ELSE
    BEGIN
        SELECT @NewNotificationEventId = ne.notification_event_id
        FROM pt.notification_event AS ne WHERE ne.dedupe_key = @ReplacementDedupeKey;

        SELECT @NewRecipientId = nr.notification_recipient_id
        FROM pt.notification_recipient AS nr
        WHERE nr.notification_event_id = @NewNotificationEventId
          AND nr.recipient_user_id = @SalesLeadId AND nr.channel = @InAppChannel;

        IF @NewRecipientId IS NULL
            THROW 59567, N'dedupe exists but Sales Lead InApp recipient missing.', 1;
    END

    IF NOT EXISTS (
        SELECT 1 FROM pt.notification_attempt AS na
        WHERE na.notification_recipient_id = @NewRecipientId
    )
        THROW 59568, N'Post-insert verification failed: notification_attempt missing for replacement recipient.', 1;

    IF NOT EXISTS (
        SELECT 1 FROM pt.approval_step WHERE step_id = @StepId AND reviewer_user_id = @SalesLeadId AND status = N'Pending'
    )
        THROW 59569, N'Post-update verification failed: step reviewer.', 1;

    IF NOT EXISTS (
        SELECT 1 FROM pt.approval_request WHERE approval_request_id = @RequestId AND version_id = @VersionId AND status = N'Pending'
    )
        THROW 59570, N'Post-update verification failed: approval_request unchanged pending on V2.', 1;

    IF EXISTS (SELECT 1 FROM pt.pricing_version WHERE case_id = @CaseId AND version_number = 3)
        THROW 59571, N'GUARD FAILED: V3 must not exist.', 1;

    IF NOT EXISTS (
        SELECT 1
        FROM pt.version_financial_result AS vfr
        INNER JOIN @VfrBaseline AS b ON b.version_id = vfr.version_id
        WHERE (vfr.onshore_cost = b.onshore_cost OR (vfr.onshore_cost IS NULL AND b.onshore_cost IS NULL))
          AND (vfr.offshore_cost = b.offshore_cost OR (vfr.offshore_cost IS NULL AND b.offshore_cost IS NULL))
          AND (vfr.bench_cost = b.bench_cost OR (vfr.bench_cost IS NULL AND b.bench_cost IS NULL))
          AND (vfr.additional_cost = b.additional_cost OR (vfr.additional_cost IS NULL AND b.additional_cost IS NULL))
          AND (vfr.ip_product_cost = b.ip_product_cost OR (vfr.ip_product_cost IS NULL AND b.ip_product_cost IS NULL))
          AND (vfr.ip_product_revenue = b.ip_product_revenue OR (vfr.ip_product_revenue IS NULL AND b.ip_product_revenue IS NULL))
          AND (vfr.total_cost = b.total_cost OR (vfr.total_cost IS NULL AND b.total_cost IS NULL))
          AND (vfr.total_revenue = b.total_revenue OR (vfr.total_revenue IS NULL AND b.total_revenue IS NULL))
          AND (vfr.cm_pct = b.cm_pct OR (vfr.cm_pct IS NULL AND b.cm_pct IS NULL))
          AND (vfr.projected_onshore_gm_pct = b.projected_onshore_gm_pct
               OR (vfr.projected_onshore_gm_pct IS NULL AND b.projected_onshore_gm_pct IS NULL))
          AND (vfr.projected_offshore_gm_pct = b.projected_offshore_gm_pct
               OR (vfr.projected_offshore_gm_pct IS NULL AND b.projected_offshore_gm_pct IS NULL))
          AND (vfr.total_projected_gm_pct = b.total_projected_gm_pct
               OR (vfr.total_projected_gm_pct IS NULL AND b.total_projected_gm_pct IS NULL))
          AND (vfr.calculator_revision = b.calculator_revision
               OR (vfr.calculator_revision IS NULL AND b.calculator_revision IS NULL))
          AND (vfr.calculated_at = b.calculated_at OR (vfr.calculated_at IS NULL AND b.calculated_at IS NULL))
    )
        THROW 59572, N'Post-update verification failed: V2 financial values changed.', 1;

    IF NOT EXISTS (
        SELECT 1 FROM pt.notification_recipient AS nr
        WHERE nr.notification_recipient_id = @WrongRecipientRecordId
          AND nr.recipient_user_id = @WrongRecipientUserIdSnapshot
          AND nr.status = @WrongRecipientStatusSnapshot
          AND nr.channel = @WrongRecipientChannelSnapshot
          AND (nr.sent_at = @WrongRecipientSentAtSnapshot OR (nr.sent_at IS NULL AND @WrongRecipientSentAtSnapshot IS NULL))
    )
        THROW 59573, N'Post-update verification failed: source notification recipient history altered.', 1;

    IF (
        SELECT COUNT_BIG(*) FROM pt.notification_recipient AS nr
        WHERE nr.channel = N'Email' AND nr.status IN (N'Queued', N'Sent', N'Failed', N'Retry Pending')
    ) <> @HistEmailQueuedCount
        THROW 59574, N'Post-update verification failed: unrelated Email notification count changed.', 1;

  /* --- Pre-commit verification --- */
    SELECT N'pre_commit_verification' AS section,
           (SELECT case_status FROM pt.pricing_case WHERE case_id = @CaseId) AS case_status,
           (SELECT reviewer_user_id FROM pt.approval_step WHERE step_id = @StepId) AS step_reviewer_user_id,
           (SELECT version_status FROM pt.pricing_version WHERE version_id = @VersionId) AS version_status,
           (SELECT status FROM pt.approval_request WHERE approval_request_id = @RequestId) AS request_status,
           @NewNotificationEventId AS replacement_notification_event_id,
           @NewRecipientId AS replacement_notification_recipient_id,
           @OperatorRepairEventId AS operator_data_repair_event_id,
           @VersionLinkedEventId AS approval_submitted_version_linked_event_id;

    IF @Execute = 1
    BEGIN
        COMMIT TRANSACTION;
        PRINT N'PT5A pending approval repair committed.';
    END
    ELSE
    BEGIN
        ROLLBACK TRANSACTION;
        PRINT N'Dry-run OK — set @Execute = 1 to commit.';
    END
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;