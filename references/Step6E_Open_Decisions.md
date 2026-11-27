# Step 6E-A — Open Financial and Architecture Decisions

**Status:** Pending business/technical confirmation. Prioritized questions are based on the actual workbook and backend, not presumed approvals.

| ID | Priority | Decision / question | Why it matters | Evidence | Suggested owner |
|---|---|---|---|---|---|
| FIN-01 | BLOCKER | Is resource revenue calculated from editable `effective_price_rate × billable hours`, or backsolved from cost and target CM? | Both methods produce different results when prices are edited. | Regional sheets `K9`, `M9`; backend `effective_price_rate` | Pricing leadership / Finance |
| FIN-02 | BLOCKER | Does resource cost use billable hours only, all committed hours, or a conditional unused-capacity charge? Precisely define `unused_capacity_covered=True/False`. | Directly changes cost and CM. | Regional `L9`; backend `unused_capacity_covered`, computed unused % | Tech COE / Finance |
| FIN-03 | BLOCKER | Is workbook 5% bench loading (`Margin_Summary!H8`) retained, replaced, or combined with unused-capacity rules? | Risk of double counting. | `Margin_Summary!C8/H8` | Finance |
| FIN-04 | BLOCKER | What are approved baseline Cost $/hr and Price $/hr sources, rate precedence, currency and override audit rules? | Step 6D stores both original and effective rates but does not resolve them. | Rate-card `G4/K4`; `pt.draft_resource` fields | Finance / Data Mapping |
| FIN-05 | BLOCKER | How should four Additional Costs items be entered, saved, allocated and included in regional/overall GM? Does an unsaved edit remain excluded? | New workflow differs from workbook IP/product placeholder. | `IP_Product Cost!G15`; updated Price Track requirements | Finance / Tech COE |
| FIN-06 | BLOCKER | What fixed overhead amount is unavoidable per hour, by region/role, and how should a below-floor price be flagged? | Cannot implement reliable price-floor warning without inputs. | Leadership fixed-overhead requirement; no verified formula | Finance leadership |
| FIN-07 | HIGH | Are projected Onshore/Offshore GM formulas from vertical normalized ratios still approved? Are 35%/40% targets benchmarks or approval gates? | Prevents conflating projected GM, CM and target GM. | `Margin_Summary!F6:F7`; `Vertical-Based GM Calculation!N2:O8` | Pricing leadership |
| FIN-08 | HIGH | Are workbook normalization assumptions (`R1=0.8`, special TMT/RCM handling) current and maintained? | Historical ratios may not reflect current pricing policy. | `Vertical-Based GM Calculation!M2:O8` | Finance |
| FIN-09 | HIGH | What is the correct simulation GM lookup? `Margin_Summary!F18:F19` points to blank vertical rows 15–21 in the inspected file. | Prevents incorrect simulation outputs. | `Margin_Summary!F18:F19`; vertical sheet `A15:C21` | Workbook owner |
| FIN-10 | HIGH | Should IP/product revenue/cost remain a separate component or be replaced by Additional Costs? | Avoids omission or double counting. | `IP_Product Cost` and `Margin_Summary!C9:D9` | Finance |
| FIN-11 | HIGH | What happens for zero revenue, missing rates, invalid verticals, 100% target CM, and missing FX? | Workbook uses `IFERROR` strings/zeros that are unsafe API semantics. | `Margin_Summary!E6:E10`, `D18`; rate `IFERROR(VLOOKUP...,0)` | Finance / Backend owner |
| FIN-12 | HIGH | What are approved decimal precision, rounding stage, USD conversion date and FX source? | Affects reproducibility and audit. | Decimal schema; rate card `J4/K4` | Finance |
| FIN-13 | HIGH | Which users (Tech COE, sales, approvers) may view/edit estimates and financial results? | Creator-only Step 6D authorization may block workflow. | `services/resources.py` | Product owner / Security |
| FIN-14 | HIGH | What is the concurrency rule for editing a Working Draft (last-write-wins vs version conflict)? | Live test shows atomic pairs, not lost-update prevention. | Step 6D resource service; no version token | Product / Engineering |
| FIN-15 | HIGH | How should Business Unit, Capability and project vertical map to cases and rates? Is a schema change approved? | Required inputs not present in inspected resource schema. | `schemas/resources.py`; workbook `Margin_Summary!C4` | Data architect / Product |
| FIN-16 | HIGH | How will the Project Track connection receive database-enforced read-only privileges for real data? | Current Windows principal has elevated sandbox rights. | Step 6B/6D known exception | DBA / Security |
| FIN-17 | MEDIUM | Is the workbook PM warning (>4 FTE without PM role) required in Price Track, and which roles count? | Advisory calculation requires role taxonomy. | `Margin_Summary!B14:D14` | Delivery / Tech COE |
| FIN-18 | MEDIUM | What is the intended financial snapshot/version boundary: Save Draft, Apply Scenario, or Submit for Approval? | Prevents unsaved changes entering financial totals or approved versions. | Price Track workflow decisions | Product / Finance |

## Suggested decision record template

For each ID capture: **decision**, **approver**, **date**, **effective version**, **formula or SQL source**, **example with expected output**, and **impact on APIs/tests**. Do not treat a suggested owner as an approval.

## Minimum decisions needed to start Step 6E-B safely

**FIN-01 through FIN-07**, plus FIN-11 and FIN-12, must be settled before implementing financial totals and GM. FIN-09 must be settled before implementing scenario projected GM. FIN-13, FIN-14 and FIN-16 should remain explicit deployment gates even if isolated pure-function development starts.

## Proposed clarification questions for Tech COE / Finance

1. If a resource is 80% billable, should the remaining 20% of capacity contribute cost to the project? What exactly does the Yes/No field mean?
2. If Tech COE manually changes selling price, should projected revenue follow that entered price or a target-CM backsolve?
3. Does bench loading apply on top of unused capacity, or is it an alternative estimate?
4. Which Additional Costs are allocated to Onshore, Offshore or overall totals, and when do they become financially effective?
5. How do we calculate the minimum allowed selling price from fixed overhead, and should breaches block approval or merely warn?
6. Should projected regional GM use vertical-based workbook multipliers while 35% and 40% remain targets?

**Do not proceed with a final financial engine until blocking decisions are documented and approved.**
