# Step 6G snapshot readiness

**Immutable candidate preparation is implemented; SQL Server snapshot persistence is blocked.** Candidate contains case/draft/revision/actor/time, Decimal financial assumptions, complete draft resource fields, committed cost tuples and Step 6E provisional financial preview with blockers. It is frozen and never automatically created by scenario Save or Apply.

Blockers: deployed version DDL and constraints, durable Save Draft status, source-draft and content-revision storage, version-number/duplicate allocation, a supported non-submittable financial status (or approved final results), and real SQL Server transaction/rollback verification. Version 9002 remains future-effective; approval submission and decisions stay disabled. No Step 6H work began.
