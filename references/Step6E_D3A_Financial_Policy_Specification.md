# Step 6E-D3A — Financial Policy Specification

**Status:** Source reconciliation complete; application pricing-policy approval remains partial. **No implementation or database changes.**

## Evidence inspected
- `Margin Calculator_new 1(7).xlsx`, nine sheets, formulas inspected without recalculating or modifying the workbook.
- `PriceTrack_Step6E_D2_Source_And_Reports(1).zip`, including `calculations/workbook.py`, `calculations/reference_totals.py`, `services/financial.py`, `schemas/financial.py`, and D2 reports.
- Earlier Step 6E-D1 rules, mapping and open-decision documents.
- User-reported local baseline: **52 passed, 15 skipped** (not rerun here).

## Verified reference mathematics — not automatic application policy
1. `Revenue & Cost_Onshore!L9` and `Revenue & Cost_Offshore !L9`: people × months × hours/month × billability fraction × rate-card cost/hour. `O4=160` on both sheets. The offshore sheet name includes a trailing space.
2. Both regional `M9`: row cost / (1 − target CM). `E5=0.5` in this workbook. This is **target-CM-derived revenue**, not the editable selling-price method.
3. Both regional `L29/M29`: sum rows 9–28. `Margin_Summary!C6:D7` links these totals; `E6/E7` calculates regional CM as (revenue−cost)/revenue, without a zero guard.
4. `Margin_Summary!H8=0.05`, `C8=H8*(C6+C7)` describes reference bench loading; this is not approved to stack with unused-capacity cost.
5. `Margin_Summary!F6/F7`: regional CM × vertical normalized GM ratio (`O2:O8` for Onshore; `N2:N8` for Offshore). `Vertical-Based GM Calculation!R1=0.8` is a workbook assumption, not necessarily current approved policy.
6. `Margin_Summary!C10/D10`: summed workbook cost/revenue components; the four modern Additional Costs categories are not established by this summary.

## Confirmed current backend behavior
- `EffortInputs` validates positive people/months/hours and billability between 0 and 1; `effort()` returns committed hours, billable hours and unused-capacity percentage.
- `reference_row` and `reference_regions` are pure Decimal workbook-reference functions with explicit cost rate and target CM inputs. They do **not** choose a commercial pricing mode.
- `FinancialService.preview()` retrieves draft hours and resource rows through creator-scoped access; `FinancialPreview.status='blocked'`, financial totals remain `None` and blockers are returned. No financial quote is issued.
- Resource rows store original/effective cost and selling rates, delivery side and `unused_capacity_covered`, but the backend does not establish a final rate resolver or financial policy.

## Policy gates — do not silently implement
- **FIN-01:** Editable `effective_price_rate × billable_hours` versus target-CM-derived revenue: decision required; keep reference outputs separate.
- **FIN-02/03:** Whether to charge unused capacity and whether 5% bench applies additionally: decision required, avoid double counting.
- **FIN-04/12:** Rate provenance, override precedence, FX source/date, calculation rounding: decision required; do not treat workbook's hardcoded FX divisor 93 as current approved FX.
- **FIN-05/10/18:** Four saved Additional Costs and their allocation, IP/product treatment, save/commit boundary: decision required.
- **FIN-06:** Fixed-overhead cost floor and warning threshold: missing rate/allocation input.
- **FIN-07/08/15:** Project vertical, normalized factors, 35%/40% targets versus projected GM: decision required. Targets are benchmarks, not calculated GM.
- **FIN-09:** Simulation GM lookup references blank-looking vertical rows 15–21 in prior inspection; verify before use.
- **FIN-11/13/14/16:** Error semantics, role authorization, concurrent-edit policy and database-enforced Project Track read-only access remain separate gates.

## Acceptance boundary
D3A documents source evidence and decisions. D3B may implement additional **pure, explicit-input reference calculations** without publishing final totals. Production-style financial-summary activation requires recorded owner, approval date, formula version, sample expected results, and authorized source mappings for every relevant gate.
