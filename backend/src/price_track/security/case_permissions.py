"""Pricing case permission keys and assignment contract (deny-by-default).

Global grants use Project Track dbo.access_* tables.
Case-scoped grants use pt.case_assignment when columns are verified on PriceTrack_Dev.
"""

# --- Verified application permission keys (used only when dbo.access_role_permission is seeded) ---
# Pricing Case creation is org-scoped: granted only via dbo.access_* — never pt.case_assignment.
PRICING_CASE_CREATE = 'pricing:create'
PRICING_CASE_READ = 'pricing:case:read'
PRICING_CASE_WRITE = 'pricing:case:write'
PRICING_APPROVAL_DECIDE = 'pricing:approval:decide'  # Step 6G — blocked until write contract verified
PRICING_AGREEMENT_RECORD = 'pricing:agreement:record'  # Step 6H — blocked
PRICING_ADMIN_READ = 'pricing:admin:read'
PRICING_ADMIN_WRITE = 'pricing:admin:write'
# Cost visibility in Live Mode (supplemental dbo.user_roles role financial_view).
PRICING_FINANCIAL_VIEW = 'pricing:financial:view'
FINANCIAL_VIEW_ROLE = 'financial_view'

# --- Verified pt.case_assignment.assignment_role values (PriceTrack_Dev, SSMS) ---
SALES_ASSIGNMENT_ROLE = 'Sales'
TECH_COE_ASSIGNMENT_ROLE = 'Tech COE'
# Development dashboard mappings (local_dev_client_partner_bu_head_assignments.sql):
CLIENT_PARTNER_ASSIGNMENT_ROLE = 'Client Partner'
BU_HEAD_ASSIGNMENT_ROLE = 'BU Head'

# --- Proposed role matrix (NOT active until SQL proposal is reviewed and applied) ---
PROPOSED_ROLE_READ = frozenset({
    'tech_coe',
    'client_partner',
    'sales',
    'hr',
    'reviewer',
    'bu_head',
    'admin',
})
PROPOSED_ROLE_WRITE = frozenset({'tech_coe', 'sales'})  # Requires confirmation before live activation
PROPOSED_ROLE_APPROVE = frozenset({'reviewer', 'bu_head'})  # 6G blocked separately