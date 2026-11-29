-- REVIEW ONLY. Do not execute without schema verification on PriceTrack_Dev and sandbox_project-track.
-- Confirms pt.case_assignment column contract before enabling assignment-based writes.
SET XACT_ABORT ON;

-- 1) Verified pt.case_assignment (PriceTrack_Dev, SSMS):
--    assignment_id, case_id, user_id, assignment_role, assigned_at
--    No revocation column. Application does not apply time-bound or soft-revoke rules until approved.
--    User report: 15 rows with assignment_role N'Sales' already exist.

-- 2) Proposed permission keys (Project Track — sandbox_project-track):
IF DB_NAME() NOT LIKE N'%project%' THROW 59000, N'Apply permission seeds on Project Track database only', 1;

/*
BEGIN TRY
    BEGIN TRANSACTION;

    IF NOT EXISTS (SELECT 1 FROM dbo.access_permission WHERE permission_key=N'pricing:case:read')
        INSERT INTO dbo.access_permission(permission_key,area,label,description,kind,is_sensitive,sort_order,created_at)
        VALUES (N'pricing:case:read',N'pricing',N'Read pricing case',N'Read case workspace',N'scoped',0,10,SYSUTCDATETIME());

    IF NOT EXISTS (SELECT 1 FROM dbo.access_permission WHERE permission_key=N'pricing:case:write')
        INSERT INTO dbo.access_permission(permission_key,area,label,description,kind,is_sensitive,sort_order,created_at)
        VALUES (N'pricing:case:write',N'pricing',N'Edit pricing draft',N'Mutate working draft',N'scoped',1,20,SYSUTCDATETIME());

    IF NOT EXISTS (SELECT 1 FROM dbo.access_permission WHERE permission_key=N'pricing:create')
        INSERT INTO dbo.access_permission(permission_key,area,label,description,kind,is_sensitive,sort_order,created_at)
        VALUES (N'pricing:create',N'pricing',N'Create pricing case',N'Create case from opportunity',N'org',1,5,SYSUTCDATETIME());

    -- Proposed role keys (examples — replace with approved production role_key values):
    -- tech_coe, client_partner, sales, hr, reviewer, bu_head, admin

    -- Example grant (DO NOT APPLY until role keys are approved):
    -- INSERT INTO dbo.access_role_permission(role_key,permission_key,created_at)
    -- SELECT N'tech_coe', N'pricing:case:read', SYSUTCDATETIME()
    -- WHERE NOT EXISTS (...);

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH
*/

SELECT N'RBAC proposal documentation only — uncomment after DBA review' AS migration_status;