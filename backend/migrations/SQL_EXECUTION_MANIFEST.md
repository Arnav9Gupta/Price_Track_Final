# PriceTrack_Dev — SQL execution manifest (financial contract completion)

Run each PREVIEW first. Set `@CONFIRM_APPLY = 1` only in the target APPLY file after review.

**Compile-time rule:** PREVIEW scripts must not reference `price_per_hour` in static SQL until the column exists. Scripts use `COL_LENGTH` / `sys.columns` and `sp_executesql` where needed.

| Order | PREVIEW | APPLY |
|------:|---------|-------|
| 1 | `local_dev_master_price_column_preview.sql` | `local_dev_master_price_column_apply.sql` |
| 2 | `local_dev_master_cost_rate_synthetic_preview.sql` | `local_dev_master_cost_rate_synthetic_apply.sql` (skip if 87 costs exist) |
| 3 | `local_dev_master_missing_nine_cost_preview.sql` | `local_dev_master_missing_nine_cost_apply.sql` |
| 4 | `local_dev_master_selling_price_seed_preview.sql` | `local_dev_master_selling_price_seed_apply.sql` |
| 5 | `local_dev_vertical_gm_master_schema_preview.sql` | `local_dev_vertical_gm_master_schema_apply.sql` |
| 6 | `local_dev_vertical_gm_master_synthetic_preview.sql` | `local_dev_vertical_gm_master_synthetic_apply.sql` |
| 7 | `local_dev_unused_capacity_semantics_diagnostic.sql` | *(read-only — no apply)* |
| 8 | `local_dev_scenario_financial_context_preview.sql` | `local_dev_scenario_financial_context_apply.sql` |

Optional: `local_dev_demo_financial_access_grant.sql` (permissions already granted per user).

**Note:** Do not re-run `local_dev_master_cost_rate_synthetic_apply.sql` when 87 reference cost rates are already present in `PriceTrack_Dev`.