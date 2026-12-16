/*
  local_dev_pt5a_pending_approval_repair_preview.sql
  PREVIEW — correct pending V2 approval reviewer + in-app notification for PT5A-2026-0001.

  Validated identifiers (operator SSMS inspection):
    case_id: e44070b4-c7cd-51a9-be17-f01816d3c9da
    version_id (V2): 26D8791C-034E-4EA8-A71F-8C7E30D29E47
    approval_request_id: 7DF51AF1-9A50-406D-86B9-32435B3CB65A
    approval_step_id: 074AAC1D-69B9-445E-9823-DCE24CB361B6
    wrong reviewer_user_id: A9F2BFE4-AB67-5F2F-A389-7ECE94A8D61B
    wrong notification recipient: A1114ABA-4A23-4677-BCC4-4088FF7BFDEE
    correct Sales Lead id: EC4DB569-7C19-4109-A51F-A2E7EF53334C

  Does not delete approval_request or create V3. Does not rewrite completed decisions.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59521, N'This script must run on PriceTrack_Dev only.', 1;

DECLARE @Proposal nvarchar(64) = N'PT5A-2026-0001';
DECLARE @CaseId uniqueidentifier = N'e44070b4-c7cd-51a9-be17-f01816d3c9da';
DECLARE @VersionId uniqueidentifier = N'26D8791C-034E-4EA8-A71F-8C7E30D29E47';
DECLARE @RequestId uniqueidentifier = N'7DF51AF1-9A50-406D-86B9-32435B3CB65A';
DECLARE @StepId uniqueidentifier = N'074AAC1D-69B9-445E-9823-DCE24CB361B6';
DECLARE @WrongReviewer uniqueidentifier = N'A9F2BFE4-AB67-5F2F-A389-7ECE94A8D61B';
DECLARE @WrongRecipient uniqueidentifier = N'A1114ABA-4A23-4677-BCC4-4088FF7BFDEE';
DECLARE @SalesLeadId uniqueidentifier = N'EC4DB569-7C19-4109-A51F-A2E7EF53334C';
DECLARE @ExpectedWorkflowStatus nvarchar(128) = N'Awaiting Sales Lead Approval';

SELECT N'case' AS section, pc.proposal_number, pc.case_id, pc.case_status
FROM pt.pricing_case AS pc WHERE pc.case_id = @CaseId AND pc.proposal_number = @Proposal;

SELECT N'version' AS section, pv.version_number, pv.version_id, pv.version_status
FROM pt.pricing_version AS pv WHERE pv.version_id = @VersionId AND pv.case_id = @CaseId;

SELECT N'approval_request' AS section, ar.approval_request_id, ar.version_id, ar.status, ar.submitted_at, ar.requested_by
FROM pt.approval_request AS ar WHERE ar.approval_request_id = @RequestId;

SELECT N'approval_step' AS section, s.step_id, s.reviewer_role_key, s.reviewer_user_id, s.status, s.sequence_number
FROM pt.approval_step AS s WHERE s.step_id = @StepId AND s.approval_request_id = @RequestId;

SELECT N'version_financial_result' AS section, vfr.total_revenue, vfr.total_cost, vfr.cm_pct, vfr.actual_overall_gm_pct
FROM pt.version_financial_result AS vfr WHERE vfr.version_id = @VersionId;

SELECT N'workflow_notification' AS section,
       nr.recipient_id, nr.recipient_user_id, nr.status, ne.channel, ne.notification_type
FROM pt.notification_recipient AS nr
INNER JOIN pt.notification_event AS ne ON ne.notification_event_id = nr.notification_event_id
WHERE nr.recipient_user_id IN (@WrongRecipient, @SalesLeadId)
  AND ne.approval_request_id = @RequestId
ORDER BY nr.recipient_user_id, nr.created_at;

SELECT N'approval_submitted_event' AS section, ce.event_id, ce.version_id, ce.event_type, ce.occurred_at
FROM pt.case_event AS ce
WHERE ce.case_id = @CaseId AND ce.event_type = N'ApprovalSubmitted'
ORDER BY ce.occurred_at DESC;

SELECT N'guards' AS section,
       CASE WHEN EXISTS (SELECT 1 FROM pt.approval_step WHERE step_id = @StepId AND reviewer_user_id = @WrongReviewer AND status = N'Pending') THEN N'ok' ELSE N'step_mismatch' END AS step_guard,
       CASE WHEN EXISTS (SELECT 1 FROM pt.approval_request WHERE approval_request_id = @RequestId AND status = N'Pending') THEN N'ok' ELSE N'request_not_pending' END AS request_guard,
       CASE WHEN EXISTS (SELECT 1 FROM dbo.auth_users WHERE id = @SalesLeadId AND status = N'active') THEN N'ok' ELSE N'sales_lead_inactive' END AS reviewer_guard;

PRINT N'Apply with local_dev_pt5a_pending_approval_repair_apply.sql after guards show ok.';