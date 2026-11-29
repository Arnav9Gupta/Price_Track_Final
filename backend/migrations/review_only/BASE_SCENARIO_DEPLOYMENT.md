# Base Scenario capture — ARLML899 deployment notes (review only)

## Configuration (required to enable automatic capture)

Set environment variable on the FastAPI host **before** the first eligible Pricing Case is created (do not use a hardcoded code default):

```text
BASE_CAPTURE_ELIGIBLE_SINCE_UTC=<verified-UTC-go-live-instant>
```

Format: `YYYY-MM-DDTHH:MM:SSZ` (seconds required; trailing `Z` required unless a numeric UTC offset is used).

Rules:

- Must be ISO-8601 with explicit UTC (`Z`) or numeric offset.
- Missing, empty, or invalid value → **automatic Base capture disabled** (Save Draft still works).
- Only Pricing Cases with `created_at` **on or after** this instant (UTC) are eligible.
- Historical cases are never backfilled.

`pricing_case.created_at` is stored as **naive UTC** per `CaseService.create`; comparisons normalize aware values to UTC.

## Unique index (optional, recommended)

Script: `base_scenario_unique_index_proposal.sql`

Enforces at most **one** active `scenario_kind = Base` row per `case_id` (`deleted_at IS NULL`).

### Preflight — duplicate Base rows (read-only)

Run on PriceTrack_Dev **before** applying the index:

```sql
SELECT case_id, COUNT(*) AS active_base_rows
FROM pt.pricing_scenario
WHERE scenario_kind = N'Base' AND deleted_at IS NULL
GROUP BY case_id
HAVING COUNT(*) > 1;
```

Expected: **zero rows**. Resolve duplicates manually per governance before creating the index.

### Post-deploy smoke

```sql
SELECT case_id, scenario_id, scenario_kind, scenario_name, captured_draft_revision, created_at
FROM pt.pricing_scenario
WHERE scenario_kind = N'Base' AND deleted_at IS NULL
ORDER BY created_at;
```