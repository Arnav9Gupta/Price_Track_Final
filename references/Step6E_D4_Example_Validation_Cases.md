# Step 6E-D4 — Financial Policy Worked Examples (NOT APPROVED QUOTES)

These examples demonstrate why unresolved policies change financial results. They are **comparison fixtures**, not Finance-approved expected quotes. Currency: illustrative USD; no FX or rounding policy applied.

## Example A: Two competing revenue methods

Inputs: Onshore 2 people × 6 months × 160 hours/month × 80% billability = **1,536 billable hours**. Effective cost $55/hour; editable selling price $105/hour; workbook target CM 50% (`Revenue & Cost_Onshore!E5`).

| Measure | Reference calculation | Result |
|---|---|---:|
| Committed hours | 2 × 6 × 160 | 1,920 |
| Billable hours | 1,920 × 0.8 | 1,536 |
| Workbook row cost | 1,536 × 55 | $84,480 |
| Workbook target-CM revenue | 84,480 / (1 − 0.50) | $168,960 |
| Editable-price revenue | 1,536 × 105 | $161,280 |
| Revenue difference | 168,960 − 161,280 | $7,680 |
| Target-mode CM | (168,960 − 84,480) / 168,960 | 50% |
| Editable-price CM (same cost basis) | (161,280 − 84,480) / 161,280 | ~47.619% |

**FIN-01 decision:** Which revenue is authoritative? Do not silently use both or select one based on convenience.

## Example B: Unused capacity cost treatment

At 80% billability, unused hours = 1,920 − 1,536 = **384**. At $55/hr:

| Cost basis | Calculation | Result |
|---|---|---:|
| Billable hours only | 1,536 × 55 | $84,480 |
| All committed hours | 1,920 × 55 | $105,600 |
| Difference | 384 × 55 | $21,120 |

**FIN-02/03 decision:** Define what `unused_capacity_covered=True/False` means, whether 5% bench applies, and how double counting is prevented.

## Example C: Projected GM is not a target

Workbook `Margin_Summary!F6` multiplies regional CM by a vertical-specific normalized Onshore GM ratio (`Vertical-Based GM Calculation!O2:O8`). The 35% Onshore and 40% Offshore targets are **benchmarks**, not automatic outputs. Without an approved case vertical and maintained factor, projected GM must be unavailable.

## Example D: Saved Additional Costs

The workbook's `Margin_Summary!C10=SUM(C6:C9)` includes Onshore, Offshore, bench and IP/product components; it does **not** prove how the four new Additional Costs categories are saved or allocated. Unsaved values must not enter final totals. FIN-05/10/18 must define the persistence boundary and allocation before implementation.

## Verification notes

Workbook formula references inspected in `Margin Calculator_new 1(7).xlsx`: `Revenue & Cost_Onshore!E5/O4/L9/M9`, `Margin_Summary!C8/H8/C10/F6/F7`, and `Vertical-Based GM Calculation!M2:O8/R1`. No workbook modification or Excel recalculation was performed. These examples use explicit arithmetic and must be reviewed by Finance/Tech COE before becoming accepted regression fixtures.
