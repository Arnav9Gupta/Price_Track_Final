# Step 6G reviewer authorization readiness

**Read-only candidate discovery implemented; approval authority remains blocked.** The current sandbox has no verified pricing approval permission or role grant. Version 9002 is future-effective; version 9001 is synthetic. Leadership Review and Leadership Approval are unmapped. Matching sandbox roles must never be interpreted as permission to approve.

For later approval operation implementation, obtain approved role-to-authority mapping, explicit `dbo.access_permission` key and `dbo.access_role_permission` grants, trusted user authentication, source-of-truth case/organization scope, verified stage status and sequencing, approved governance effective window, and safe immutable submission snapshots. Validate read-only queries against local SQL Server using the application read-only principal; test concurrency and decisions only in a separately authorized phase. No schema changes, emails or Step 6H work occurred.
