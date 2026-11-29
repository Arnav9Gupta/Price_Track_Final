-- REVIEW ONLY. Do not execute without policy approval. Does not modify existing Sales rows.
-- Purpose: grant case-scoped Tech COE read/write via pt.case_assignment for live verification.
SET XACT_ABORT ON;

/*
Verified schema (PriceTrack_Dev, SSMS):
  pt.case_assignment(assignment_id, case_id, user_id, assignment_role, assigned_at)

Verified existing data:
  All 15 cases have assignment_role = N'Sales' for pricing_case.created_by.
  No Tech COE rows exist today.

Application contract (CaseAccessService):
  assignment_role must be exactly N'Tech COE' for assignee read/write (draft Editable for write).
  assignment_role = N'Sales' does NOT grant Tech COE workspace access.

Example — add a second assignment row (same case, different user) for a Tech COE estimator:
  Do NOT UPDATE existing Sales rows.

INSERT INTO pt.case_assignment (assignment_id, case_id, user_id, assignment_role, assigned_at)
SELECT NEWID(),
       c.case_id,
       :tech_coe_user_id,  -- UUID of active dbo.auth_users estimator
       N'Tech COE',
       SYSUTCDATETIME()
FROM pt.pricing_case AS c
WHERE c.case_id = :case_id
  AND NOT EXISTS (
    SELECT 1 FROM pt.case_assignment AS a
    WHERE a.case_id = c.case_id
      AND a.user_id = :tech_coe_user_id
      AND a.assignment_role = N'Tech COE'
  );
*/

SELECT N'Tech COE case assignment proposal — documentation only' AS migration_status;