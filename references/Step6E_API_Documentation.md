# Step 6E — API Documentation

GET /pricing-cases/{case_id}/draft/financial-summary uses existing authenticated_principal and creator-only case scope. A successful read returns HTTP 200 with status=blocked, Onshore/Offshore committed_hours and billable_hours, line unused_capacity_pct, null financial totals and explicit blocker/warning arrays. Decimal values are strings. 401 unauthenticated; 403 unauthorized case; 404 missing draft; 422 invalid stored inputs; 503 database error. No calculation writes occur. Empty resources return blocked, not fabricated financial zeros.
