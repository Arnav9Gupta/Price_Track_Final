# Financial Calculation Contract (Live Mode)

Authoritative rules for Pricing Track Live Mode financial calculations, Financial Summary, and What-If Simulator. **Bench Loading is out of scope** — consume existing bench output only; do not change bench formulas.

## Source of truth

| Layer | Role |
|-------|------|
| `backend/src/price_track/calculations/approved_core.py` | Resource and project cost/revenue (backend) |
| `backend/src/price_track/calculations/financial_contract.py` | COLA/discount order, regional CM, actual GM, fixed-overhead warnings |
| `backend/src/price_track/services/financial.py` | Draft financial-summary preview (persisted rows + committed Additional Costs) |
| `frontend/src/domain/calc.ts` | Immediate UI calculations (must match backend semantics) |
| `frontend/src/domain/financialContract.ts` | Client parity helpers |

Historical approved versions and saved scenario `financial_preview` snapshots are frozen; do not recompute them with new master rates.

## Reference vs effective rates

- **Reference master cost** → `pt.master_cost_rate.cost_per_hour` (or prototype lookup when master not configured).
- **Reference master price** → `pt.master_cost_rate.price_per_hour` when column present; else prototype selling grid.
- **Annual CTC** = reference master cost × **2080** (read-only; never uses effective cost).
- **Effective cost/price** = `pt.draft_resource.effective_*`; editable on working drafts.
- **Original saved cost** = baseline for fixed-overhead warning (50% threshold).

Missing reference CTC → display **Reference missing**; Total Cost/Revenue still compute from effective rates when effort inputs are valid.

## Unused capacity (`unused_capacity_covered` / UI `covered`)

| UI | SQL bool | Total cost hours |
|----|----------|------------------|
| Yes | `true` | Available = People × Months × 160 |
| No | `false` | Billable = Available × Billability |

Total Revenue always uses **billable** hours × effective price. Changing price does not affect cost; changing CTC does not affect revenue.

100% billability: coverage choice does not change cost hours.

## Effort

- Hours per month = **160** (from `pt.working_draft.hours_per_month` on backend).
- Billability stored as **fraction** in SQL (0.80 = UI 80%).

## Totals

- **Regional resource cost/revenue** — sum of rows per side; regional CM = (rev − cost) / rev (resource only).
- **Bench** — existing **5%** of combined resource cost (unchanged implementation).
- **Total project cost** = resource + bench + **committed** Additional Costs (PT5B_1–4).
- **Final net revenue** (Renewals) — COLA on base resource revenue, then discount; see `financial_contract.apply_cola_and_discount`.

## Additional Costs

- Item total = Quantity × Unit Cost × Months.
- Unsaved staging edits do not affect Financial Summary totals.
- Empty committed set ⇒ **zero** additional cost (no FIN-05 block for new drafts).

## Governance blockers vs calculation

- FIN-05 remains when additional-cost metadata is inconsistent (partial save).
- FIN-06/07/12 are **warnings** for preview; they do not null valid provisional totals.
- Official quote approval remains governed separately (`status: blocked` on API).

## What-If Simulator

- Uses same `preview_inputs` / `approved_core` for saved scenarios.
- Base Scenario = last saved working draft snapshot; Current Draft = live workspace (`calc.ts` + committed ODC).
- Apply Scenario is explicit; save does not apply.

## SQL (development)

Execution order (each APPLY file has its own `@CONFIRM_APPLY`):

1. `local_dev_master_price_column_preview.sql` / `_apply.sql`
2. `local_dev_master_missing_nine_cost_preview.sql` / `_apply.sql`
3. Selling-price seed (after price column) — use administration UI or future `local_dev_master_selling_price_*` scripts
4. Optional Vertical GM master seed (when table created)

Preserve existing 87 cost rows; idempotent inserts only.

## Net revenue (Renewals)

- **Base revenue** = sum of regional resource revenues (billable × effective price).
- **COLA** (Renewals only, when `version_cola` snapshot or active rule applies): base × (1 + cola_fraction).
- **Discount** (from `working_draft.discount_pct`, fraction 0–1): result × (1 − discount).
- **Overall CM** = (total project cost − final net revenue) / final net revenue.
- **Regional CM** excludes bench and Additional Costs.

## Actual vs projected GM

- **Projected**: fixed 35% Onshore, 40% Offshore (illustrative).
- **Actual**: Regional CM × normalized ratio from `pt.vertical_gm_ratio` when configured for `working_draft.vertical`.
- Missing ratio → actual GM null; calculation blockers vs `quote_blockers` separated (`FIN-07` on quote only).

## Pricing Master

- `cost_per_hour` and `price_per_hour` on `pt.master_cost_rate`.
- Reference Annual CTC from cost only; defaults apply to new rows without overwriting saved effective rates.

## Known limitations

- Live financial-summary GET reflects **persisted** resources until save; Financial Summary UI uses **immediate** `calc.ts` for current inputs.
- Scenario engine may reject non-5% bench snapshots (by design).
- Actual GM requires Vertical GM Master data; projected GM fixed at 35% / 40%.