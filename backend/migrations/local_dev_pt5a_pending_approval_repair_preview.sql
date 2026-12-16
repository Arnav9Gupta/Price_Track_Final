/*
  local_dev_pt5a_pending_approval_repair_preview.sql
  READ-ONLY — PT5A-2026-0001 pending V2 approval reviewer + in-app notification repair preview.

  Cursor does not execute this script.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59531, N'This script must run on PriceTrack_Dev only.', 1;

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
DECLARE @WorkflowDisplayStatus nvarchar(128) = N'Awaiting Sales Lead Approval';
DECLARE @TransitionSlug nvarchar(64) = N'awaiting_sales_lead';
DECLARE @ReplacementDedupeKey nvarchar(256) =
    N'awp|r:7DF51AF1-9A50-406D-86B9-32435B3CB65A|t:awaiting_sales_lead|u:EC4DB569-7C19-4109-A51F-A2E7EF53334C';

/* --- Schema preflight --- */
DECLARE @RequiredObjects TABLE (obj sysname NOT NULL PRIMARY KEY);
INSERT INTO @RequiredObjects (obj) VALUES
    (N'pt.pricing_case'),
    (N'pt.pricing_version'),
    (N'pt.version_financial_result'),
    (N'pt.approval_request'),
    (N'pt.approval_step'),
    (N'pt.notification_event'),
    (N'pt.notification_recipient'),
    (N'pt.notification_attempt'),
    (N'pt.case_event'),
    (N'pt.case_assignment'),
    (N'dbo.auth_users'),
    (N'dbo.user_roles'),
    (N'dbo.access_permission'),
    (N'dbo.access_role_permission');

SELECT N'schema_object_missing' AS guard, o.obj
FROM @RequiredObjects AS o
WHERE OBJECT_ID(o.obj, N'U') IS NULL;

IF EXISTS (SELECT 1 FROM @RequiredObjects AS o WHERE OBJECT_ID(o.obj, N'U') IS NULL)
    THROW 59530, N'Schema preflight failed — see schema_object_missing.', 1;

DECLARE @RequiredColumns TABLE (table_name sysname NOT NULL, column_name sysname NOT NULL, PRIMARY KEY (table_name, column_name));
INSERT INTO @RequiredColumns (table_name, column_name) VALUES
    (N'pt.notification_event', N'notification_event_id'),
    (N'pt.notification_event', N'case_id'),
    (N'pt.notification_event', N'version_id'),
    (N'pt.notification_event', N'event_type'),
    (N'pt.notification_event', N'dedupe_key'),
    (N'pt.notification_event', N'created_at'),
    (N'pt.notification_recipient', N'notification_recipient_id'),
    (N'pt.notification_recipient', N'notification_event_id'),
    (N'pt.notification_recipient', N'recipient_user_id'),
    (N'pt.notification_recipient', N'channel'),
    (N'pt.notification_recipient', N'status'),
    (N'pt.notification_recipient', N'sent_at'),
    (N'pt.notification_recipient', N'read_at'),
    (N'pt.version_financial_result', N'version_id'),
    (N'pt.version_financial_result', N'total_revenue'),
    (N'pt.version_financial_result', N'total_cost'),
    (N'pt.version_financial_result', N'cm_pct'),
    (N'pt.version_financial_result', N'total_projected_gm_pct');

SELECT N'schema_column_missing' AS guard, rc.table_name, rc.column_name
FROM @RequiredColumns AS rc
LEFT JOIN sys.columns AS c ON c.object_id = OBJECT_ID(rc.table_name) AND c.name = rc.column_name
WHERE c.column_id IS NULL;

IF EXISTS (
    SELECT 1 FROM @RequiredColumns AS rc
    LEFT JOIN sys.columns AS c ON c.object_id = OBJECT_ID(rc.table_name) AND c.name = rc.column_name
    WHERE c.column_id IS NULL
)
    THROW 59530, N'Schema preflight failed — column missing.', 1;

IF COL_LENGTH(N'pt.version_financial_result', N'actual_overall_gm_pct') IS NOT NULL
    SELECT N'schema_note' AS section,
           N'actual_overall_gm_pct exists on this database; repair scripts use total_projected_gm_pct per deployed Dev contract' AS message;

/* --- Case status policy evidence --- */
SELECT N'pricing_case_check_constraints' AS section,
       cc.name AS constraint_name,
       OBJECT_DEFINITION(cc.object_id) AS definition
FROM sys.check_constraints AS cc
WHERE cc.parent_object_id = OBJECT_ID(N'pt.pricing_case');

SELECT N'pricing_case_status_samples' AS section, pc.case_status, COUNT(*) AS row_count
FROM pt.pricing_case AS pc
GROUP BY pc.case_status
ORDER BY pc.case_status;

SELECT N'backend_persisted_case_status_policy' AS section,
       N'ApprovalSubmissionService / ApprovalDecisionService call update_case_status with workflow_status_for_active_step label' AS source,
       @WorkflowDisplayStatus AS initial_sales_lead_workflow_label,
       N'UI may show this label while pricing_case.case_status persists the same string when no narrower CK applies' AS note;

/* --- Sales Lead eligibility --- */
DECLARE @DecideSeeded bit = CASE WHEN EXISTS (SELECT 1 FROM dbo.access_permission WHERE permission_key = @PermDecide) THEN 1 ELSE 0 END;

SELECT N'sales_lead_eligibility' AS section,
       u.id, u.email, u.status,
       STUFF((
           SELECT N',' + ur.role
           FROM dbo.user_roles AS ur
           WHERE ur.user_id = u.id AND ur.is_active = 1
           FOR XML PATH(N''), TYPE
       ).value(N'.', N'nvarchar(max)'), 1, 1, N'') AS active_roles,
       @DecideSeeded AS decide_permission_seeded
FROM dbo.auth_users AS u
WHERE u.id = @SalesLeadId;

/* --- Case / version --- */
SELECT N'case' AS section, pc.proposal_number, pc.case_id, pc.case_status
FROM pt.pricing_case AS pc
WHERE pc.case_id = @CaseId AND pc.proposal_number = @Proposal;

SELECT N'version_v2' AS section, pv.version_number, pv.version_id, pv.version_status, pv.case_id
FROM pt.pricing_version AS pv
WHERE pv.version_id = @VersionId AND pv.case_id = @CaseId;

SELECT N'version_financial_v2' AS section,
       vfr.total_revenue,
       vfr.total_cost,
       vfr.cm_pct,
       vfr.total_projected_gm_pct AS actual_overall_gm_via_total_projected_gm_pct,
       vfr.calculated_at
FROM pt.version_financial_result AS vfr
WHERE vfr.version_id = @VersionId;

/* --- Approval request / step --- */
SELECT N'approval_request' AS section,
       ar.approval_request_id, ar.version_id, ar.status, ar.submitted_at, ar.requested_by,
       ar.route_snapshot
FROM pt.approval_request AS ar
WHERE ar.approval_request_id = @RequestId;

SELECT N'route_snapshot_inspection' AS section,
       ar.route_snapshot,
       CASE WHEN ar.route_snapshot IS NULL THEN N'null'
            WHEN ISJSON(ar.route_snapshot) = 1 THEN N'json'
            ELSE N'opaque_text' END AS snapshot_format,
       CASE WHEN ar.route_snapshot LIKE N'%' + CAST(@WrongReviewerUserId AS nvarchar(36)) + N'%'
            THEN N'contains_wrong_reviewer_uuid_operator_metadata_only'
            ELSE N'no_reviewer_uuid_in_snapshot_apply_will_not_modify' END AS reviewer_uuid_in_snapshot
FROM pt.approval_request AS ar
WHERE ar.approval_request_id = @RequestId;

SELECT N'approval_step_pending' AS section,
       s.step_id, s.approval_request_id, s.reviewer_role_key, s.reviewer_user_id, s.status, s.sequence_number
FROM pt.approval_step AS s
WHERE s.step_id = @StepId;

SELECT N'reviewer_change_preview' AS section,
       CAST(@WrongReviewerUserId AS nvarchar(36)) AS current_reviewer_user_id,
       CAST(@SalesLeadId AS nvarchar(36)) AS proposed_reviewer_user_id;

/* --- Sales case assignment --- */
SELECT N'sales_case_assignment' AS section, ca.assignment_id, ca.user_id, u.email
FROM pt.case_assignment AS ca
LEFT JOIN dbo.auth_users AS u ON u.id = ca.user_id
WHERE ca.case_id = @CaseId AND ca.assignment_role = @SalesRole;

/* --- Exact notification under repair --- */
SELECT N'source_notification_recipient' AS section,
       nr.notification_recipient_id,
       nr.notification_event_id,
       nr.recipient_user_id,
       nr.channel,
       nr.status,
       nr.sent_at,
       nr.read_at
FROM pt.notification_recipient AS nr
WHERE nr.notification_recipient_id = @WrongRecipientRecordId;

SELECT N'source_notification_event' AS section,
       ne.notification_event_id,
       ne.case_id,
       ne.version_id,
       ne.event_type,
       ne.dedupe_key,
       ne.created_at
FROM pt.notification_event AS ne
WHERE ne.notification_event_id = @SourceNotificationEventId;

SELECT N'replacement_notification_dedupe_preview' AS section,
       @ReplacementDedupeKey AS proposed_dedupe_key,
       CASE WHEN EXISTS (SELECT 1 FROM pt.notification_event WHERE dedupe_key = @ReplacementDedupeKey) THEN N'event_already_exists'
            ELSE N'will_insert_new_event_per_contract' END AS dedupe_status;

SELECT N'existing_sales_lead_inapp_for_case' AS section,
       ne.notification_event_id,
       ne.dedupe_key,
       ne.event_type,
       nr.notification_recipient_id,
       nr.recipient_user_id,
       nr.channel,
       nr.status,
       nr.read_at
FROM pt.notification_event AS ne
INNER JOIN pt.notification_recipient AS nr ON nr.notification_event_id = ne.notification_event_id
WHERE ne.case_id = @CaseId
  AND ne.event_type = N'ApprovalWorkflowProgress'
  AND nr.recipient_user_id = @SalesLeadId
  AND nr.channel = N'InApp';

/* --- ApprovalSubmitted history --- */
SELECT N'approval_submitted_events' AS section,
       ce.event_id,
       ce.version_id,
       ce.event_type,
       ce.occurred_at,
       ce.details_json
FROM pt.case_event AS ce
WHERE ce.case_id = @CaseId
  AND ce.event_type = N'ApprovalSubmitted'
ORDER BY ce.occurred_at DESC;

DECLARE @TargetApprovalSubmittedEventId uniqueidentifier;
SELECT @TargetApprovalSubmittedEventId = ce.event_id
FROM pt.case_event AS ce
WHERE ce.case_id = @CaseId
  AND ce.event_type = N'ApprovalSubmitted'
  AND ISJSON(ce.details_json) = 1
  AND LOWER(JSON_VALUE(ce.details_json, N'$.approval_request_id')) = LOWER(CAST(@RequestId AS nvarchar(36)));

SELECT N'approval_submitted_event_match' AS section,
       @TargetApprovalSubmittedEventId AS matched_event_id,
       CASE WHEN @TargetApprovalSubmittedEventId IS NULL THEN N'not_found' ELSE N'ok' END AS match_status;

SELECT N'approval_submitted_correction_plan' AS section,
       N'append_only' AS strategy,
       N'OperatorDataRepair + optional ApprovalSubmittedVersionLinked case_event (audit only)' AS action,
       N'CaseEventReadService lists raw pt.case_event rows — does NOT rewrite ApprovalSubmitted.version_id FK/display' AS review_history_api_note;

/* --- Guards summary --- */
SELECT N'guards' AS section,
       CASE WHEN EXISTS (SELECT 1 FROM pt.pricing_case WHERE case_id = @CaseId AND proposal_number = @Proposal) THEN N'ok' ELSE N'case_mismatch' END AS case_guard,
       CASE WHEN EXISTS (SELECT 1 FROM pt.pricing_version WHERE version_id = @VersionId AND case_id = @CaseId AND version_number = 2 AND version_status = N'Submitted') THEN N'ok' ELSE N'version_v2_guard' END AS version_guard,
       CASE WHEN EXISTS (SELECT 1 FROM pt.approval_request WHERE approval_request_id = @RequestId AND version_id = @VersionId AND status = N'Pending') THEN N'ok' ELSE N'request_guard' END AS request_guard,
       CASE WHEN EXISTS (
           SELECT 1 FROM pt.approval_step
           WHERE step_id = @StepId AND approval_request_id = @RequestId AND status = N'Pending'
             AND reviewer_role_key = N'sales_lead' AND reviewer_user_id = @WrongReviewerUserId
       ) THEN N'ok' ELSE N'step_guard' END AS step_guard,
       CASE WHEN EXISTS (
           SELECT 1 FROM dbo.auth_users WHERE id = @SalesLeadId AND status = N'active' AND LOWER(email) = LOWER(@SalesLeadEmail)
       ) THEN N'ok' ELSE N'sales_lead_auth' END AS sales_lead_auth_guard,
       CASE WHEN EXISTS (
           SELECT 1 FROM dbo.user_roles WHERE user_id = @SalesLeadId AND is_active = 1 AND role IN (N'sales', N'sales_lead')
       ) THEN N'ok' ELSE N'sales_lead_role' END AS sales_lead_role_guard,
       CASE WHEN EXISTS (
           SELECT 1 FROM pt.case_assignment WHERE case_id = @CaseId AND assignment_role = @SalesRole AND user_id = @SalesLeadId
       ) THEN N'ok' ELSE N'sales_assignment_not_sales_lead_run_sales_repair_first' END AS sales_assignment_guard,
       CASE WHEN EXISTS (
           SELECT 1 FROM pt.notification_recipient AS nr
           WHERE nr.notification_recipient_id = @WrongRecipientRecordId
             AND nr.recipient_user_id = @WrongReviewerUserId
             AND nr.notification_event_id = @SourceNotificationEventId
             AND nr.channel = N'InApp' AND nr.status = N'Sent'
       ) THEN N'ok' ELSE N'source_recipient_guard' END AS source_recipient_guard,
       CASE WHEN EXISTS (
           SELECT 1 FROM pt.notification_event AS ne
           WHERE ne.notification_event_id = @SourceNotificationEventId
             AND ne.case_id = @CaseId AND ne.version_id = @VersionId
             AND ne.event_type = N'ApprovalWorkflowProgress'
       ) THEN N'ok' ELSE N'source_event_guard' END AS source_event_guard,
       CASE WHEN NOT EXISTS (
           SELECT 1 FROM pt.approval_request AS ar
           INNER JOIN pt.pricing_version AS pv ON pv.version_id = ar.version_id
           WHERE pv.case_id = @CaseId AND ar.status = N'Pending' AND ar.approval_request_id <> @RequestId
       ) THEN N'ok' ELSE N'other_pending_request' END AS duplicate_pending_guard;

PRINT N'Preview complete.';
PRINT N'Set @RepairOperatorUserId (active admin) and @ProposedCaseStatus in apply script after reviewing pricing_case_check_constraints.';
PRINT N'Apply order: (1) local_dev_demo_sales_assignment_repair_apply.sql (2) local_dev_pt5a_pending_approval_repair_apply.sql';