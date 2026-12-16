/*
  local_dev_demo_sales_assignment_repair_preview.sql
  PREVIEW ONLY — remap stale Sales assignments on 15 demo opportunities to the active Sales Lead persona.

  Target database: PriceTrack_Dev only.
  Correct Sales Lead (dbo.auth_users.id): EC4DB569-7C19-4109-A51F-A2E7EF53334C (sales.lead@example.com)

  Stale assignment user_id values observed in SSMS:
    A9F2BFE4-AB67-5F2F-A389-7ECE94A8D61B
    AE110E21-E1FF-512C-804F-36B39F0CBDED
    F5D5CF37-E21F-55C5-B238-C9E59F730BD4
    F29AB601-6DD4-5D06-A720-C309CE68B6CE

  Cursor does not execute this script. Run manually in SSMS after review.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    THROW 59501, N'This script must run on PriceTrack_Dev only.', 1;
END;

DECLARE @SalesLeadEmail nvarchar(320) = N'sales.lead@example.com';
DECLARE @SalesLeadId uniqueidentifier = N'EC4DB569-7C19-4109-A51F-A2E7EF53334C';
DECLARE @SalesRole nvarchar(64) = N'Sales';
DECLARE @ExpectedProposalCount int = 15;
DECLARE @ExpectedStaleAssignmentRows int;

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

SELECT N'target_sales_lead' AS check_name,
       u.id, u.email, u.status, ur.role
FROM dbo.auth_users AS u
LEFT JOIN dbo.user_roles AS ur ON ur.user_id = u.id AND ur.is_active = 1
WHERE u.id = @SalesLeadId;

IF NOT EXISTS (
    SELECT 1 FROM dbo.auth_users WHERE id = @SalesLeadId AND status = N'active' AND LOWER(email) = LOWER(@SalesLeadEmail)
)
    THROW 59502, N'Active Sales Lead demo account not found at expected dbo.auth_users.id.', 1;

IF NOT EXISTS (
    SELECT 1 FROM dbo.user_roles WHERE user_id = @SalesLeadId AND is_active = 1 AND role IN (N'sales', N'sales_lead', N'reviewer')
)
    THROW 59503, N'Sales Lead account lacks an active reviewer-capable dbo.user_roles row.', 1;

SELECT N'demo_cases' AS section, pc.proposal_number, pc.case_id, pc.case_status
FROM pt.pricing_case AS pc
INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
ORDER BY pc.proposal_number;

IF (SELECT COUNT(*) FROM pt.pricing_case AS pc INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number) <> @ExpectedProposalCount
    THROW 59504, N'Expected 15 demo pricing cases — verify proposal list.', 1;

SELECT N'current_sales_assignments' AS section,
       pc.proposal_number,
       ca.user_id AS current_user_id,
       u.email AS current_email,
       CASE WHEN su.user_id IS NOT NULL THEN N'stale_id' ELSE CASE WHEN u.id IS NULL THEN N'missing_auth' ELSE N'other' END END AS bucket
FROM pt.pricing_case AS pc
INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
INNER JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
LEFT JOIN dbo.auth_users AS u ON u.id = ca.user_id
LEFT JOIN @StaleUsers AS su ON su.user_id = ca.user_id
ORDER BY pc.proposal_number, ca.user_id;

SELECT @ExpectedStaleAssignmentRows = COUNT(*)
FROM pt.pricing_case AS pc
INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
INNER JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
INNER JOIN @StaleUsers AS su ON su.user_id = ca.user_id;

SELECT N'summary' AS section,
       @ExpectedStaleAssignmentRows AS stale_sales_assignment_rows,
       @ExpectedProposalCount AS demo_proposals,
       @SalesLeadId AS proposed_sales_lead_id;

SELECT N'proposed_updates' AS section,
       pc.proposal_number,
       ca.case_id,
       ca.user_id AS from_user_id,
       @SalesLeadId AS to_user_id
FROM pt.pricing_case AS pc
INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
INNER JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
INNER JOIN @StaleUsers AS su ON su.user_id = ca.user_id
ORDER BY pc.proposal_number;

SELECT N'duplicate_sales_assignments' AS section,
       pc.proposal_number,
       COUNT(*) AS sales_rows
FROM pt.pricing_case AS pc
INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
INNER JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
GROUP BY pc.proposal_number
HAVING COUNT(*) > 1;

PRINT N'Preview complete. Use local_dev_demo_sales_assignment_repair_apply.sql with @ConfirmApply = 1 to commit.';