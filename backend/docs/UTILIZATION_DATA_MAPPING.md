# Utilization vs prior SOW — source-to-target mapping

| Business field | Source system | Source table / API | Source column | Join key | Unit | Refresh | Availability |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Contracted weekly hours (prior SOW) | Project Track | Prior SOW / contract allocation (TBD) | `weekly_contracted_hours` (proposed) | `opportunity_id` → pricing case | hours/week | Batch / on demand | **Not connected in PriceTrack_Dev** |
| Actual weekly hours | Resource / allocation system | Allocation actuals (TBD) | `actual_weekly_hours` | `opportunity_id` or project id | hours/week | Periodic sync (TBD) | **Not connected in PriceTrack_Dev** |
| Contract end date | Salesforce | Opportunity / contract object | Contract end (not `Close Date`) | `opportunity_id` | calendar date | Salesforce sync | **Partial** — Live UI may fall back to opportunity `close_date` when `pt.pricing_case.contract_end_date` is unset |
| Opportunity region (COLA) | Salesforce (Project Track reader) | Opportunity list API | `region` | `opportunity_id` | text | Reader on case open | **Available** |
| Regional COLA % (master) | Price Track | `pt.cola_rule` | `cola_pct` | `region_ref` | percent | Admin/EVP save | **Available** when rule exists |

Optional Price Track persistence (`step6g_renewal_utilization_apply.sql`) adds `prior_sow_weekly_hours`, `actual_weekly_hours`, and `contract_end_date` on `pt.pricing_case` for integration targets only. **Do not fabricate values** in migrations or seeds.

Until Project Track and resource-system feeds are wired, utilization notifications and UI remain in the **unavailable** state documented in the Renewal workspace API (`utilization_unavailable_reason`).