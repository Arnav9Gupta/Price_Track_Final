# Price Track — Step 6E-D4 Integration Readiness Checklist

**Basis:** Latest Step 6E-D3B backend package and its readiness report, Step 6E-D3A decision matrix, `Margin Calculator_new 1(7).xlsx`. No database or code changes in D4.

## Can be used now (reference / non-quote only)

- [x] Decimal-based effort: committed hours, billable hours, unused capacity percentage.
- [x] Separate Onshore and Offshore effort aggregation in the read-only preview.
- [x] Pure workbook-reference row cost = billable hours × reference cost/hr.
- [x] Pure workbook target-CM revenue = reference cost / (1 − target CM), with invalid 100% target rejected.
- [x] Pure editable-price comparison = billable hours × explicitly provided price/hr.
- [x] Pure reference regional/project aggregation and CM (without bench, IP, Additional Costs, FX or GM).
- [x] Financial Summary GET endpoint is registered and authentication-protected.
- [x] FinancialPreview intentionally reports **blocked** for full totals.
- [x] User-reported local test baseline: **64 passed, 15 skipped** (not rerun here).

**Display requirement:** Label all reference values as non-binding illustrative calculations. Never treat a reference project aggregate as the workbook's full `Margin_Summary!C10/D10` or a client quote.

## Must be approved before enabling full quote totals

- [ ] FIN-01 authoritative revenue mode and override precedence.
- [ ] FIN-02 unused capacity cost truth table.
- [ ] FIN-03 bench loading and double-counting rule.
- [ ] FIN-04 rate lookup, provenance, effective-rate precedence and currency.
- [ ] FIN-05 saved Additional Costs persistence and allocation.
- [ ] FIN-10 IP/Product inclusion versus replacement.
- [ ] FIN-11 missing/zero/error API behavior.
- [ ] FIN-12 rounding and FX rules.
- [ ] FIN-18 saved/committed state and financial snapshot boundary.
- [ ] Approved numerical fixtures for all activated formulas.

## Additional gates before projected GM and fixed-cost alerts

- [ ] FIN-07 projected regional GM ratio methodology and 35%/40% target meaning.
- [ ] FIN-08 maintained vertical normalization factor source and effective dates.
- [ ] FIN-15 authoritative case vertical mapping.
- [ ] FIN-06 fixed overhead floor input and warning/block policy.
- [ ] FIN-09 corrected simulation GM lookup (only if simulator enters scope).

## Security / consistency gates

- [ ] FIN-13 approved role-based financial view/edit scope; retain creator-only restriction until replaced.
- [ ] FIN-14 concurrency strategy for financial preview vs concurrent resource updates.
- [ ] FIN-16 database-enforced Project Track read-only access before using real Project Track data.
- [ ] Financial Summary GET never changes rates, drafts, versions, approvals or source records.
- [ ] Authentication is not bypassed in Swagger; tests use test-only overrides.

## Recommended D4 → integration implementation order

1. Capture signed decision records and numeric examples for FIN-01, 02, 03, 04, 05, 10, 11, 12, 18.
2. Check actual SQL schema, source ownership and persisted-versus-unsaved Additional Costs contract. If missing, stop and request schema design approval rather than inventing fields.
3. Implement pure policy-specific Decimal calculations behind explicit, versioned inputs. Keep reference math separate.
4. Add independently checked expected-value fixtures, edge cases and workbook parity comparisons. Cached workbook outputs are not independently recalculated Excel results.
5. Add read-only API integration only after access and consistency rules are defined; maintain `blocked` for missing mandatory inputs.
6. Enable projected GM and fixed-cost warnings only after their specific approvals.
7. Run non-writing pytest suite on Windows Python 3.13, preserve existing 64-passed/15-skipped baseline, then review opt-in SQL tests separately.
8. Confirm no changes to Project Track, SQL schema, authentication settings or historical pricing records.
9. Update implementation/readiness/test reports and obtain explicit sign-off before Step 6F.

## Exit criteria

**D4 documentation complete:** policy inventory, decision ownership, numerical examples and integration gates recorded.  
**Full engine ready:** all required financial policies approved and implemented; deterministic calculations and authenticated API tests pass; unsupported states remain blocked; approved integration tests pass. These are separate milestones.
