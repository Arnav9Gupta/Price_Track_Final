/*
  local_dev_demo_sales_assignment_repair_apply.sql
  CONTROLLED APPLY — remap stale Sales assignments to active Sales Lead on 15 demo opportunities.

  Requires @ConfirmApply = 1 AND @Execute = 1 after preview script review.
  Default: transaction rolled back (dry-run) when @Execute = 0.

  Cursor does not execute this script.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 59511, N'This script must run on PriceTrack_Dev only.', 1;

DECLARE @ConfirmApply bit = 0;
DECLARE @Execute bit = 0;
DECLARE @OperatorNote nvarchar(256) = N'Remap stale demo Sales assignments to sales.lead@example.com';
DECLARE @SalesLeadId uniqueidentifier = N'EC4DB569-7C19-4109-A51F-A2E7EF53334C';
DECLARE @SalesRole nvarchar(64) = N'Sales';
DECLARE @ExpectedUpdates int;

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
    THROW 59512, N'Set @ConfirmApply = 1 after reviewing preview output.', 1;

IF NOT EXISTS (SELECT 1 FROM dbo.auth_users WHERE id = @SalesLeadId AND status = N'active')
    THROW 59513, N'Active Sales Lead account missing.', 1;

IF EXISTS (
    SELECT pc.proposal_number
    FROM pt.pricing_case AS pc
    INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
    INNER JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
    GROUP BY pc.proposal_number
    HAVING COUNT(*) > 1
)
    THROW 59514, N'Duplicate Sales assignments detected — resolve before apply.', 1;

SELECT @ExpectedUpdates = COUNT(*)
FROM pt.pricing_case AS pc
INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
INNER JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
INNER JOIN @StaleUsers AS su ON su.user_id = ca.user_id;

IF @ExpectedUpdates < 1
    THROW 59515, N'No stale Sales assignment rows matched — aborting.', 1;

BEGIN TRY
    BEGIN TRANSACTION;

    IF OBJECT_ID(N'dbo.pt_assignment_audit', N'U') IS NOT NULL
    BEGIN
        INSERT INTO dbo.pt_assignment_audit (audit_id, case_id, assignment_role, from_user_id, to_user_id, operator_note, occurred_at)
        SELECT NEWID(), ca.case_id, @SalesRole, ca.user_id, @SalesLeadId, @OperatorNote, SYSUTCDATETIME()
        FROM pt.pricing_case AS pc
        INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
        INNER JOIN pt.case_assignment AS ca ON ca.case_id = pc.case_id AND ca.assignment_role = @SalesRole
        INNER JOIN @StaleUsers AS su ON su.user_id = ca.user_id;
    END;

    UPDATE ca
    SET ca.user_id = @SalesLeadId
    FROM pt.case_assignment AS ca
    INNER JOIN pt.pricing_case AS pc ON pc.case_id = ca.case_id
    INNER JOIN @TargetProposals AS tp ON tp.proposal_number = pc.proposal_number
    INNER JOIN @StaleUsers AS su ON su.user_id = ca.user_id
    WHERE ca.assignment_role = @SalesRole;

    IF @@ROWCOUNT <> @ExpectedUpdates
        THROW 59516, N'Updated row count mismatch — rolled back.', 1;

    IF @Execute = 1
    BEGIN
        COMMIT TRANSACTION;
        PRINT CONCAT(N'Committed ', @ExpectedUpdates, N' Sales assignment update(s).');
    END
    ELSE
    BEGIN
        ROLLBACK TRANSACTION;
        PRINT CONCAT(N'Dry-run OK — would update ', @ExpectedUpdates, N' row(s). Set @Execute = 1 to commit.');
    END
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;