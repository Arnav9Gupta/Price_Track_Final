# Step 6C readiness

**Not ready to declare Step 6B complete.** Foundation code and tests exist, but dependency installation, FastAPI startup, pytest execution and both live SQL Server connection/permission checks are unverified. Obtain results from an approved Windows Python 3.13 environment. Confirm least-privilege Project Track SELECT-only account using `HAS_PERMS_BY_NAME` and DBA grants; Python read-only sessions alone cannot enforce access.

Before any Step 6C write API is exposed, integrate a verified authentication provider and scoped authorization. The current principal dependency rejects access by default; tests may override it only in their own app instance. Price Track schema and Project Track mapping remain unchanged. Do not proceed to Step 6C without user approval and passing critical Step 6B tests.
