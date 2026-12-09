# HR employee cost request API (Live)

Persistence uses **append-only** `pt.case_event` rows with `event_type = HrEmployeeCostRequest`. No new tables are required for the feature branch; optional future normalization to `pt.hr_cost_request` can mirror the same JSON contract.

## Endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/pricing-cases/{case_id}/hr-employee-cost` | Workspace (read-only sections + `can_edit`) |
| POST | `/pricing-cases/{case_id}/hr-employee-cost/save-draft` | Assigned HR SPOC draft save |
| POST | `/pricing-cases/{case_id}/hr-employee-cost/submit` | Assigned HR SPOC submit + notify requester |

## Authorization

- **Read:** existing case scope (`ResourceService.scope`).
- **Write:** `assigned_hr_user_id` must equal authenticated `principal.user_id` and `status` in `Assigned`, `Draft`, `DetailsPartial`.
- Notifications do **not** grant write access.

## Raising requests (Tech COE)

Request creation from the pricing workspace remains on the existing roadmap; events can be inserted by a future `POST /hr-employee-cost/raise` or resource-level hook using the same JSON shape documented in `HrEmployeeCostRepository`.