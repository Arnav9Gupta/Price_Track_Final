# Proposed API usage
All business routes require authenticated_principal; it returns 401 until a real provider is integrated. Tests alone override it. POST /pricing-cases additionally requires the server-assigned pricing:create capability in Principal.roles; client-supplied actor/roles are forbidden.

GET /opportunities supports offset >=0, limit 1..100, stage, owner and sort=opportunity_id|name|stage. GET /opportunities/{opportunity_id} returns one source record (404 missing; 409 ambiguous). GET /pricing-cases supports offset/limit. GET /pricing-cases/{UUID} and /pricing-cases/by-opportunity/{id} return a case or 404.

POST /pricing-cases accepts {"opportunity_id":"006TEST","currency_code":"USD","hours_per_month":160,"bench_loading_pct":0.05}. Assumptions are explicit test/operator inputs, not approved defaults. It returns 201 with case_id, opportunity_id, proposal_number, case_status, created_by and created_at; duplicate requests return 409. Invalid input returns 422; unauthorized 401/403; database failures 503 with sanitized messages. Existing /health endpoints are retained.
