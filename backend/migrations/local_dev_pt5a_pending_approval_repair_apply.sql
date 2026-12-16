/*
  local_dev_pt5a_pending_approval_repair_apply.sql
  CONTROLLED APPLY for PT5A-2026-0001 pending V2 approval reviewer + notification recipient.

  @ConfirmApply = 1 and @Execute = 1 required to commit.
  Inserts a replacement in-app notification row when required; does not mutate Sent delivery history silently.

  Seven unrelated historical Email/Queued notifications for other missing users are untouched.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59531, N'This script must run on PriceTrack_Dev only.', 1;

DECLARE @ConfirmApply bit = 0;
DECLARE @Execute bit = 0;
DECLARE @Proposal nvarchar(64) = N'PT5A-2026-0001';
DECLARE @CaseId uniqueidentifier = N'e44070b4-c7cd-51a9-be17-f01816d3c9da';
DECLARE @VersionId uniqueidentifier = N'26D8791C-034E-4EA8-A71F-8C7E30D29E47';
DECLARE @RequestId uniqueidentifier = N'7DF51AF1-9A50-406D-86B9-32435B3CB65A';
DECLARE @StepId uniqueidentifier = N'074AAC1D-69B9-445E-9823-DCE24CB361B6';
DECLARE @WrongReviewer uniqueidentifier = N'A9F2BFE4-AB67-5F2F-A389-7ECE94A8D61B';
DECLARE @WrongRecipient uniqueidentifier = N'A1114ABA-4A23-4677-BCC4-4088FF7BFDEE';
DECLARE @SalesLeadId uniqueidentifier = N'EC4DB569-7C19-4109-A51F-A2E7EF53334C';
DECLARE @WorkflowStatus nvarchar(128) = N'Awaiting Sales Lead Approval';
DECLARE @OperatorNote nvarchar(256) = N'PT5A-2026-0001 pending V2 reviewer repair';

IF @ConfirmApply <> 1
    THROW 59532, N'Set @ConfirmApply = 1 after preview guards.', 1;

IF NOT EXISTS (
    SELECT 1 FROM pt.pricing_case WHERE case_id = @CaseId AND proposal_number = @Proposal
)
    THROW 59533, N'Case / proposal mismatch.', 1;

IF NOT EXISTS (
    SELECT 1 FROM pt.approval_step
    WHERE step_id = @StepId AND approval_request_id = @RequestId
      AND reviewer_user_id = @WrongReviewer AND status = N'Pending'
)
    THROW 59534, N'Pending approval step guard failed — aborting.', 1;

IF NOT EXISTS (
    SELECT 1 FROM pt.approval_request WHERE approval_request_id = @RequestId AND status = N'Pending' AND version_id = @VersionId
)
    THROW 59535, N'Approval request guard failed.', 1;

BEGIN TRY
    BEGIN TRANSACTION;

    UPDATE pt.approval_step
    SET reviewer_user_id = @SalesLeadId
    WHERE step_id = @StepId AND reviewer_user_id = @WrongReviewer;

    IF @@ROWCOUNT <> 1
        THROW 59536, N'approval_step reviewer update did not affect exactly one row.', 1;

    UPDATE pt.pricing_case
    SET case_status = @WorkflowStatus
    WHERE case_id = @CaseId AND case_status = N'Draft';

    IF COL_LENGTH(N'pt.case_event', N'version_id') IS NOT NULL
    BEGIN
        UPDATE ce
        SET ce.version_id = @VersionId
        FROM pt.case_event AS ce
        WHERE ce.case_id = @CaseId
          AND ce.event_type = N'ApprovalSubmitted'
          AND ce.version_id IS NULL
          AND ce.details_json LIKE N'%' + CONVERT(nvarchar(36), @RequestId) + N'%';
    END;

    IF EXISTS (
        SELECT 1
        FROM pt.notification_recipient AS nr
        INNER JOIN pt.notification_event AS ne ON ne.notification_event_id = nr.notification_event_id
        WHERE nr.recipient_user_id = @WrongRecipient
          AND ne.approval_request_id = @RequestId
          AND ne.channel = N'InApp'
          AND nr.status = N'Sent'
    )
    AND NOT EXISTS (
        SELECT 1
        FROM pt.notification_recipient AS nr
        INNER JOIN pt.notification_event AS ne ON ne.notification_event_id = nr.notification_event_id
        WHERE nr.recipient_user_id = @SalesLeadId
          AND ne.approval_request_id = @RequestId
          AND ne.channel = N'InApp'
    )
    BEGIN
        DECLARE @SrcEvent uniqueidentifier;
        SELECT TOP (1) @SrcEvent = ne.notification_event_id
        FROM pt.notification_event AS ne
        WHERE ne.approval_request_id = @RequestId AND ne.channel = N'InApp'
        ORDER BY ne.created_at DESC;

        IF @SrcEvent IS NOT NULL
        BEGIN
            INSERT INTO pt.notification_recipient (
                recipient_id, notification_event_id, recipient_user_id, status, created_at
            )
            SELECT NEWID(), @SrcEvent, @SalesLeadId, N'Sent', SYSUTCDATETIME()
            WHERE NOT EXISTS (
                SELECT 1 FROM pt.notification_recipient
                WHERE notification_event_id = @SrcEvent AND recipient_user_id = @SalesLeadId
            );
        END
    END;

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