# Step 6G reviewer authorization service contract

`ReviewerDirectory(project_session)` runs only two parameterized SELECT queries against `sandbox_project-track`: `assignments(role_key)` joins `dbo.access_assignment` to active `dbo.access_role`; `grants(role_key,permission_key)` joins `dbo.access_role_permission` to `dbo.access_permission`. No writes or cross-database transaction are used. The caller must provide a Project Tracker read-only session.

`ReviewerResolver(directory, role_mapping, permission_mapping).resolve(stages, submitter_id, scope_type, scope_key, governance_active=False, now=None)` returns ordered `ReviewerResolution` records with authority, sequence, outcome, candidate role/count, reason and reviewer UUID only on `RESOLVED`. No HTTP endpoint or approval-decision permission is created. Inputs `governance_active`, stage completion and scope must come from trusted persisted state; never trust a client's assertion. `resolve_band(selected_band, governance_repository, ...)` reads ordered `governance_band_approver` rows, requires a unique positive sequence and `approval_mode='Sequential'`, and hands those stages to `resolve`. Unknown mode returns `CONFIGURATION_INACTIVE`.

| Outcome | Meaning |
|---|---|
| `RESOLVED` | Exactly one non-submitter in the exact scope, current role assignment, explicit approved permission mapping and verified role grant, active governance and next sequential stage. A candidate for a future authorized service, not an approval. |
| `NO_ASSIGNMENT` | No currently valid assignment for role. |
| `AMBIGUOUS_ASSIGNMENT` | More than one candidate or mixed submitter/non-submitter assignments without an approved selection rule. |
| `MISSING_PERMISSION` | Permission mapping missing or no explicit `access_role_permission` and `access_permission` match. |
| `SCOPE_MISMATCH` | Active role exists, but none matches every supplied exact scope field. |
| `SELF_APPROVAL_BLOCKED` | Only eligible candidate is submitter. |
| `UNMAPPED_ROLE` | No role mapping, including leadership authorities. |
| `CONFIGURATION_INACTIVE` | Governance inactive, stage completed/out of order, or invalid sequential configuration. |

`ends_at` is exclusive; `starts_at` inclusive; `revoked_at` always disqualifies. Timestamps from SQL Server `datetime2` are interpreted as UTC. Multiple assignments for the same user are deduplicated; multiple users are never resolved by sorting. No sensitive user fields beyond resolved UUID are returned.
