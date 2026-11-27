# Step 6E-D3B — Implementation and Validation Plan

**Starting point:** Latest D2 source package; user-reported local Python 3.13 baseline **52 passed, 15 skipped**. D3A did not modify code or run tests. Never treat skipped live SQL tests as passed in this run.

## Phase 0 — Protect baseline
1. Archive current backend and retain `.env`/`.venv` locally, outside shared ZIPs.
2. Confirm D2 source tree, `reference_totals.py`, blocked `FinancialPreview` contract, 52/15 local pytest baseline.
3. Record exact source commit/hash and source workbook version; no database writes.

## Phase 1 — Safe mathematical primitives (may proceed)
1. Keep pure Decimal workbook cost, target-CM reference revenue, CM and regional aggregation separate from application policy.
2. Add input validation for non-finite values, invalid CM (including 100%), missing rates, zero revenue, empty regions, and inconsistent currency metadata.
3. Extend parity fixtures to multiple workbook rows/regions; distinguish **cached Excel outputs** from recalculated workbook results.
4. Add tests for 0/100% billability, multi-row aggregation, rounding-sensitive amounts (without inventing a rounding stage), and negative/float rejection.
5. Keep live FinancialPreview blocked and read-only. Do not publish full totals as quotes.

## Phase 2 — Policy approval gates (do not silently implement)
- **Gate A FIN-01/04/11/12:** Choose selling-rate vs target-CM mode, rate resolver/override provenance, FX source and rounding/error rules. Obtain numeric examples.
- **Gate B FIN-02/03:** Define cost treatment for unused capacity and bench; test all flag combinations to prevent double counting.
- **Gate C FIN-05/10/18:** Define saved Additional Costs storage and commit boundary, regional allocation and IP/product treatment. Schema gaps require separate approval.
- **Gate D FIN-07/08/15:** Approve vertical mapping and GM normalization factors; separate 35%/40% target benchmarks from calculated GM.
- **Gate E FIN-06:** Define unavoidable fixed-cost floor and warn/block behavior.
- **Gate F FIN-13/14/16:** Approve authorization, concurrency and database-enforced Project Track read-only permissions for deployment.

## Phase 3 — Integrate only approved policies
1. Add explicit pricing-policy configuration with version and source; no implicit fallback to workbook E5 or hardcoded FX.
2. Build pure row/region/project calculations using approved cost/revenue/FX/rounding policies; validate inputs before calculation.
3. Include only saved Additional Costs per approved persistence contract; reject incomplete allocations.
4. Calculate projected regional GM only with verified vertical factors; compare to targets separately.
5. Add fixed-overhead warnings only with verified floor data; never invent thresholds.
6. Extend authenticated read-only financial endpoint only after all required dependencies are satisfied; preserve blocked/partial status for missing inputs. No scenario/approval writes.

## Phase 4 — Test and release gates
- Unit: formula parity, boundary conditions, Decimal precision, missing inputs, region split, zero revenue, invalid FX, unused-capacity truth table, bench double-count guard.
- API: 401/403/404/422, blocked vs available summary, creator scope and data redaction.
- SQL read-only: verify draft/resource joins and source provenance; do not change isolation or schemas without approval.
- Live write tests: **not part of this phase without separate opt-in**; never modify Project Track.
- Regression: from backend PowerShell, disable `RUN_LOCAL_SQL_INTEGRATION`, `RUN_CASE_TRANSACTION_TESTS`, `RUN_RESOURCE_TRANSACTION_TESTS`; run `.\.venv\Scripts\python.exe -m pytest tests -q`. Report pass/fail/skip counts.
- Deliverables: formula traceability, approved policy record, implementation diff, test report, readiness report and explicit remaining blockers.

## Exit criteria
Full financial engine is not complete until approved revenue, cost, saved Additional Costs, GM, fixed overhead, FX/rounding and role/concurrency policies are implemented and validated. D3B can close its **reference-math-only** subset separately without claiming a complete quote engine or starting Step 6F.
