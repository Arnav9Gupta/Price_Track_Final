# Financial Calculation Contract (Live Mode v2)

Authoritative rules for Pricing Track **Live Mode** financial calculations, Financial Summary, resource tables, What-If Simulator, and reconciliation with `POST /draft/financial-calculate`. **Frontend Preview / prototype HTML are out of scope** (may retain legacy 2080-hour reference display).

Historical approved versions and saved scenario `financial_preview` snapshots are frozen; do not recompute them with new master rates or formulas.

## Source of truth

| Layer | Role |
|-------|------|
| `backend/src/price_track/calculations/approved_core.py` | Resource hours, cost, revenue, chargeable unused, project bench |
| `backend/src/price_track/calculations/financial_contract.py` | COLA/discount order, regional CM, actual GM, fixed-overhead warnings |
| `backend/src/price_track/services/financial.py` | Draft financial-summary / `financial-calculate` (persisted resources + committed Additional Costs) |
| `frontend/src/domain/calc.ts` | Immediate UI calculations (must match backend semantics) |
| `frontend/src/domain/financialContract.ts` | Client parity helpers |
| `frontend/src/live/liveFormatNumbers.ts` | Live **display** rounding only |

## Annual CTC

- **Annual hours** = 160 × 12 = **1920** (`ANNUAL_HOURS`).
- **Annual CTC ($)** = **Effective Cost $/hr × 1920** (recalculates immediately when effective cost changes).
- **Cost $/hr** = Annual CTC / 1920 when editing from CTC (where supported).
- **Price $/hr changes do not change Annual CTC.**
- Default effective rates come from SQL Pricing Master (`cost_per_hour`, `price_per_hour`); Category / Role / Experience resolve reference keys.
- Manual override policy unchanged (`demoRateInputs`, effective columns on draft resources).
- Remove 2080-hour annualization from Live calculations (Preview may still show 2080 in prototype paths).

## Resource-level (Onshore and Offshore identical)

| Metric | Formula |
|--------|---------|
| Available hours | People × Months × Hours per month (160 MVP) |
| Billable hours | Available × Billability % |
| Unused capacity % | 100% − Billability % |
| Unused capacity hours | Available × Unused capacity % |
| Total resource cost | **Billable hours × Effective cost $/hr** |
| Total resource revenue | **Billable hours × Effective price $/hr** |
| Effort (person-months) | People × Months |

Resource cost **never** includes unused capacity hours in the row total, regardless of Yes/No on chargeable unused.

## Chargeable unused capacity

- **Yes** (`unused_capacity_covered` = true):  
  Chargeable unused cost = People × Months × 160 × Unused capacity % × Effective cost $/hr  
- **No**: Chargeable unused cost = 0  
- At 100% billability, chargeable unused = 0.  
- Added **only** to project **Total Bench Loading Cost** (see below).  
- Excluded from: row Total Cost, regional resource cost subtotals, regional CM/GM.  
- **Total revenue** unchanged when toggling Yes/No.  
- Do not double-count; preserve stored Yes/No flags (no auto-invert).

## Bench loading

- **Base bench** = (Onshore resource cost + Offshore resource cost) × **Bench loading %** (approved Step 6E: fixed **5%** in `approved_core.BENCH_RATE` for calculation engine).
- **Total bench loading cost** = Base bench + **Σ chargeable unused** (all resources).
- `provisional_bench_base_cost` and `provisional_chargeable_unused_cost` exposed separately on financial preview; `provisional_bench_cost` = sum.

**Known discrepancy (report only — business decision required):**

| Path | Bench % source |
|------|----------------|
| Live Financial Summary UI (`work.bench`, `calc.ts` totals) | Editable working-draft / workspace value (e.g. 5, 10, …) |
| Backend `preview_inputs` / `approved_core` | Fixed `BENCH_RATE = 5%` (`financial.py`; not `working_draft.bench_loading_pct`) |
| What-If saved scenarios | Snapshot `bench_loading_pct` at save; compare engine rejects non-5% for provisional totals |

**Decision needed:** Either (A) wire `bench_loading_pct` from SQL into backend preview while keeping chargeable-unused aggregation, or (B) lock the UI bench control to read-only 5% to match Step 6E, or (C) formally allow variable bench in backend and retire the scenario `BENCH_BLOCKER`. No silent change applied in this release.

## Regional

- Regional resource cost / revenue = sum of row totals per side.  
- Regional CM % = ((Revenue − Resource cost) / Revenue) × 100 — **excludes** bench, chargeable unused, Additional Costs.  
- **Actual GM** = Regional CM × vertical GM ratio (`pt.vertical_gm_ratio`); **Overall actual GM** = Overall CM × overall ratio.  
- **Projected GM**: Onshore 35%, Offshore 40% (fixed).  
- Guard zero revenue (no NaN/Infinity).

## Overall / project

- Base total revenue = Onshore revenue + Offshore revenue.  
- Renewals: **COLA** then **discount** on eligible net revenue (`apply_cola_and_discount`).  
- **Total project cost** = Onshore resource cost + Offshore resource cost + Total bench loading cost + **committed** Additional Costs (PT5B_1–4).  
- **Overall CM %** = ((Final net revenue − Total project cost) / Final net revenue) × 100.  
- Additional Costs affect Overall CM/GM only.  
- Fixed-overhead warning when effective cost ≤ 50% of original saved cost.

## Additional Costs

- Item total = Quantity × Unit Cost × Months.  
- Unsaved staging **must not** affect committed financial totals.  
- Empty committed set ⇒ zero additional cost.

## Dynamic dependencies (Live UI)

Financial values recalculate on input change without Save Resource Changes / Save Draft. Client `calc.ts` is authoritative for **unsaved** resource rows; backend `financial-calculate` reconciles with out-of-order response protection. Changing unused-capacity Yes/No updates bench and overall metrics only (not row cost/revenue or regional CM).

## What-If Simulator

Same formulas as workspace; Base Scenario = last saved draft snapshot; Current Draft = live inputs. Scenario Save ≠ Apply. Compare metrics use whole-number display; CM deltas in **percentage points**. Historical saved scenario numbers are not recomputed with current master rates.

## Live display formatting

- Round **for display only** via `liveFormatNumbers` (money, rates, percentages → whole numbers).  
- Full precision retained in calculation and SQL storage.  
- Editable inputs keep underlying fractional values when focused/edited.

## Governance

- `status: blocked` on official quote until approval workflow satisfied.  
- FIN-05 additional-cost metadata failures block overall totals.  
- Do not modify deployed master seeds (96 cost, 96 price, vertical GM, COLA rule) from application code.

## Mandatory acceptance tests

Implemented in `backend/tests/unit/test_approved_core.py` and `frontend/src/domain/calc.contract.selfcheck.ts` (Tests 1–8).