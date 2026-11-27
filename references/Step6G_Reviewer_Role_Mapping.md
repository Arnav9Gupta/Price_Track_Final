# Step 6G reviewer role mapping (development candidates)

These strings are examples for a configuration passed to `ReviewerResolver`, not shipped as production defaults. No UUID or staff member is assigned. Candidate source is `dbo.access_assignment.role_key`, joined to enabled `dbo.access_role`.

| Price Track authority | Project Tracker candidate role | Status |
|---|---|---|
| Delivery Lead / Practice Lead | `pt_sandbox_delivery` | Provisional; explicit approval permission missing |
| BU Head | `pt_sandbox_bu_head` | Provisional; explicit approval permission missing |
| Sales Lead | `pt_sandbox_sales` | Provisional; explicit approval permission missing |
| Leadership Review | Unmapped | `UNMAPPED_ROLE` |
| Leadership Approval | Unmapped | `UNMAPPED_ROLE` |

Do not map leadership to admin or finance. User reports seven sandbox roles and twelve active organization-level assignments. The current `permission_mapping` must remain empty until an authorized permission key is registered in `dbo.access_permission` AND granted via `dbo.access_role_permission`; the resolver returns `MISSING_PERMISSION` otherwise. Replacing role membership with `Principal.roles` is not supported.

Governance version 9002 is future-effective, while 9001 is synthetic. Neither is activated by this mapping. Scope comparison requires exact `scope_type`, `scope_key` and `scope_key_norm` from verified context. An organization-level assignment is not automatically valid for a case or another organization.
