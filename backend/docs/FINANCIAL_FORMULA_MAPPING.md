# Financial formula mapping — HTML prototype vs Live Mode

**Scope:** Price Track Live Mode (`Price_Track_Final`).  
**Reference prototype:** `frontend/src/preview/prototypeScript.reference.js` (use **final** overrides, not earlier definitions).  
**Authoritative Live engine:** FastAPI `approved_core` + `FinancialService.preview` / `ScenarioService.provisional`.  
**Bench loading:** Document discrepancies only; **do not change** Live bench behavior per product lock.

---

## Convention summary

| Topic | Prototype | Live Mode |
|--------|-----------|-----------|
| Hours per month (HPM) | `HPM = 160` constant | `pt.working_draft.hours_per_month` (typically 160) |
| Billability input | `r.bill` as 0–100 percent | `billability_pct` stored as **0–1 fraction** in SQL/API |
| Billable hours | `ppl × mo × HPM × bill/100` | `effort()`: `people × months × hours_per_month × billability_pct` |
| Rates | `lookup(side, cat, role, exp)` synthetic matrix + optional admin overlay | `effective_cost_rate` / `effective_price_rate` on `pt.draft_resource` (manual override preserved); `pt.master_cost_rate` for Administration master (display/hydration; not auto-overwriting saved draft rates) |
| Bench | `totals`: `bench = sub × (bench%/100)` on resource subtotal | Step 6E: `bench_cost = resource_cost × 0.05` (`BENCH_RATE`); draft `bench_loading_pct` retained in DB/UI; scenario engine rejects snapshots if `bench_loading_pct ≠ 0.05` |
| Projected GM | Demo policy tiers (`DB.policy`); fin UI references targets | Fixed references: Onshore **35%**, Offshore **40%** (`ONSHORE_GM_TARGET`, `OFFSHORE_GM_TARGET`) — display targets, not achieved GM |
| Additional costs | `odcResult` / ODC items in prototype | Four committed codes only: `PT5B_1`–`PT5B_4` via `aggregate_saved_costs` |
| COLA on revenue | Override `totals` (lines 296–297): `rev × (1+cola%/100) × (1-discount/100)` | Renewal COLA integrated via master `pt.cola_rule` + `pt.version_cola` snapshots; **no** automatic uplift applied in `approved_core` financial preview (report discrepancy before changing revenue math) |

---

## Per-line resource calculations

### Prototype `calcRow` (base, line 42)

**Function:** `calcRow(side, r)`  
**Final effective row math:** Lines 295, 352 — uses `rateSnapshot` when `rateKey` matches; else `lookup`.

**Formula (when inputs valid):**

```
billable_hours h = people × months × HPM × (bill / 100)
row_cost        = h × cost_rate
row_revenue     = h × price_rate
```

**Inputs:** category, role, experience, people (`ppl`), months (`mo`), billability (`bill` 0–100), rates from lookup/snapshot.  
**Outputs:** `cost`, `rev`, or `err` (`select` | `rate` | `input`).

**Live frontend:** `frontend/src/domain/calc.ts` — `calcRow()` matches billable-hour formula with `HPM`; adds **unused capacity** (see below).

**Live backend:** `calculations/workbook.effort` + `approved_core.calculate_resource`.

| Output | Prototype | Live backend |
|--------|-----------|----------------|
| Committed hours | Implicit `ppl×mo×HPM` (cost base in early calcRow) | `people × months × hours_per_month` |
| Billable hours | `h` above | `committed × billability_pct` |
| Resource cost | `h × cost` (prototype base calcRow) | If `unused_capacity_covered == true`: `billable_hours × cost_rate`; else `committed_hours × cost_rate` |
| Resource revenue | `h × price` | `billable_hours × price_rate` |
| Row CM | Via `totals` only | `contribution_margin(cost, revenue)` per row |

**Discrepancy — unused capacity:** Prototype **base** `calcRow` (line 42) does **not** add unused-hour cost. Live `calc.ts` adds cost when `covered === 'No'`:  
`extra = ppl × mo × HPM × ((100-bill)/100) × cost_rate`.  
Live backend maps `unused_capacity_covered` **bool**: `true` → cost on billable hours only; `false` → cost on full committed hours (equivalent to charging unused at cost rate). UI Yes/No must stay aligned with this bool (**do not reverse semantics**).

**Discrepancy — billability storage:** Prototype percent 0–100 vs Live fraction 0–1. Conversion at API boundary only.

---

## Project totals (`totals`)

### Prototype `totals(c, on, off, bench)` (line 43)

```
sub           = on.cost + off.cost   (resource rows, null if any row error)
bench         = round(sub × (bench / 100))
resourceCost  = sub + bench         (before ODC in later overrides)
rev           = on.rev + off.rev
cm            = (rev - cost) / rev   when rev > 0
```

**Later overrides (effective):**

- Lines 296–297: COLA/discount on **revenue** and CM after base totals.
- Lines 729–738 (`finHTML` / ODC): `total project cost = resourceCost + additionalCosts`; bench excluded from ODC label text.

**Live frontend `calc.ts` `totals()`:** Same bench pattern on subtotal; adds ODC via `odcResult`; CM uses full `t.cost` including bench + ODC.

**Live backend `calculate_project`:**

```
resource_cost = sum(row resource_cost)
bench_cost    = resource_cost × BENCH_RATE   (0.05 fixed)
total_cost    = resource_cost + bench_cost + saved_additional_cost
total_revenue = sum(row revenue)
overall_cm    = (total_revenue - total_cost) / total_revenue
```

**Discrepancy — bench input:** Prototype uses editable `w.bench` percent on subtotal. Live Step 6E financial preview **always** uses 5% via `BENCH_RATE`, independent of displayed draft `bench_loading_pct`. **Locked — report only.**

**Discrepancy — double-counting:** Bench applies once at project level on resource_cost subtotal. Unused capacity affects resource_cost only inside row math, not bench base twice. ODC is additive after bench.

---

## Additional costs

| Prototype | Live |
|-----------|------|
| `odcDefaults`, `odcResult`, legacy ODC flags | `PT5B_1` Leadership Oversight, `PT5B_2` Cost Allocations, `PT5B_3` Organization-Wide, `PT5B_4` Billing and Invoicing |
| Staged vs committed not always explicit | Only rows with `committed_total_cost`, `saved_at`, `saved_by` enter `aggregate_saved_costs` |

**Formula (committed line):** `quantity × unit_cost × months` (scenario save validates exact decimal representation).

---

## Financial Summary (UI vs API)

| Label | Prototype source | Live API field |
|-------|------------------|----------------|
| Onshore / Offshore resource cost | `t.on.cost`, `t.off.cost` | `provisional_regions[side].resource_cost` |
| Bench | `t.bench` | `provisional_bench_cost` |
| Additional costs | `t.odc.cost` | `saved_additional_cost` (aggregate) |
| Total project cost | `t.cost` (with ODC) | `provisional_total_cost` |
| Total revenue | `t.rev` (may include COLA override) | `provisional_total_revenue` (no COLA uplift in engine today) |
| Contribution margin % | `t.cm` | `provisional_overall_cm_pct` |
| Projected Onshore GM | Demo / narrative | `projected_onshore_gm_pct` = 0.35 when totals available |
| Projected Offshore GM | Demo / narrative | `projected_offshore_gm_pct` = 0.40 when totals available |

Official quote fields `total_cost`, `total_revenue`, `cm_pct` on `FinancialPreview` remain **`blocked`** until FIN-05/06/07/12 dependencies are satisfied.

---

## Renewal and Regional COLA

| Item | Prototype | Live |
|------|-----------|------|
| Master COLA | `DB.cola[]` with display `%` | `pt.cola_rule.cola_pct` **fraction** (0.03 = 3%); `domain/cola_pct.py` conversion |
| Version snapshot | `v.colaSnapshot` on version | `pt.version_cola` |
| Apply to totals | `totals` override multiplies revenue | Renewal UI/hydration only; financial preview does not multiply revenue by COLA |
| New Business | `colaSnapshot` cleared in seed | Must not apply COLA to New Business |

**Unresolved:** Whether Live should adopt prototype revenue uplift for Renewal only — **conflicts with current verified Live rules**; decide before changing `preview_inputs` or scenario engine.

---

## What-If Simulator / scenarios

| Behavior | Prototype | Live |
|----------|-----------|------|
| Storage | `localStorage`, in-memory `S.scenarios` | `pt.pricing_scenario`, `pt.scenario_resource`, `pt.scenario_additional_cost`, `pt.scenario_result` |
| Current Draft | `wv(c)` work copy | SQL `pt.draft_resource` + working draft |
| Base scenario | `ensureScenarioBase` | `scenario_kind = 'Base'`; unique per case |
| Save vs apply | Save does not apply in prototype flow | `ScenarioService.save` never applies; `apply` updates editable draft |
| Financial calc | `scenarioResult` → `totals` on snapshot | `provisional()` → same `preview_inputs` / Step 6E engine |
| Bench in snapshots | User `bench` % | Stored `bench_loading_pct`; engine requires **0.05** or blocks provisional totals |
| Compare | `compareScenarios` in prototype JS | `ScenarioService.compare` — metric diffs on `provisional_*` |
| Discount | Version `discount` % in totals override | Stored `discount_pct`; non-zero → financial blockers on scenario preview |

**Frontend:** `ScenarioFlyout.tsx`, `liveScenarioMappers.ts`, `liveScenarioSync.ts`, `scenarioUi.live.ts`.

---

## Pricing Master integration

| Lookup key | Prototype `lookup` | Live `pt.master_cost_rate` |
|------------|-------------------|----------------------------|
| Dimensions | side, category, role, experience | `delivery_side`, `category_snapshot`, `role_ref`, `experience_snapshot` |
| Price | Synthetic formula from cost | **Unresolved** — master table holds `cost_per_hour` only; price from draft `effective_price_rate` or separate rate card |
| Missing rate | `err: 'rate'` | Financial preview blocker: missing `effective_*` rates; diagnostics SQL flags gaps |

**Policy:** Do not copy prototype synthetic rates into SQL. Do not overwrite saved working draft rates when master changes.

---

## JavaScript function index (prototype)

| Function | Line(s) | Role |
|----------|---------|------|
| `calcRow` | 42, 295, 352 | Row cost/revenue |
| `totals` | 43, 296–297 | Project subtotal, bench, CM; COLA override |
| `lookup` | (earlier in file) | Synthetic rate matrix |
| `wv` | 113 | Current work copy vs saved version |
| `odcResult` | ~700+ | Additional costs |
| `scenarioPanel` / `scenarioResult` | ~780+ | What-If UI and calc |
| `sig` | 40 | Version fingerprint |

---

## Live implementation index

| Component | Path |
|-----------|------|
| Core math | `backend/src/price_track/calculations/approved_core.py`, `workbook.py` |
| Financial preview | `backend/src/price_track/services/financial.py` |
| Scenarios | `backend/src/price_track/services/scenarios.py` |
| Frontend display calc | `frontend/src/domain/calc.ts` |
| Live API mapping | `frontend/src/live/liveFinancial.ts`, `liveMappers.ts` |
| COLA | `backend/src/price_track/domain/cola_pct.py`, `repositories/cola_rules.py` |

---

## Unresolved items (no formula invented)

1. **Renewal revenue COLA multiplier** — prototype yes, Live financial engine no.  
2. **Price rate from Pricing Master** — cost master only in SQL; price resolution path TBC.  
3. **Non-USD FX** — blocked in `approved_core`; prototype uses USD synthetic only.  
4. **Negotiation discount** on scenario/version totals — stored but not applied in Step 6E engine.  
5. **Achieved vs projected GM** — projected targets fixed; achieved GM methodology (FIN-07) still blocked in preview.

---

## Bench loading discrepancy (mandatory report)

| Layer | Behavior |
|-------|----------|
| Prototype `totals` | `bench = sub × (bench%/100)` from version/work `bench` field |
| Live UI / draft | `bench_loading_pct` persisted; frontend `totals()` uses displayed bench % |
| Live backend Step 6E | Fixed `BENCH_RATE = 0.05`; `FinancialService` and scenarios use this for `provisional_bench_cost` |
| Scenario validation | `bench_loading_pct != 0.05` → provisional totals withheld |

**Action:** None (locked). Align scenario snapshots and UI displays with backend 5% policy when testing; do not change formula without explicit approval.