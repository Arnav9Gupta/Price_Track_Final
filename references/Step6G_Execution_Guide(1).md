# Step 6G execution guide

Inspect actual `PriceTrack_Dev` catalog definitions for `pt.pricing_version`, `pt.version_resource`, `pt.version_additional_cost`, `pt.version_financial_result`, `pt.governance_version`, `pt.governance_band`, `pt.governance_band_approver`, `pt.approval_request`, `pt.approval_step`, `pt.approval_decision`, `pt.case_event`, `pt.notification_event`, `pt.working_draft` and draft save tables/fields. Provide sanitized active-window governance bands and 13 approver rows including sequence/mode; verify exact 50% GM semantics. Confirm workbook revision: requested `(8)` vs attached `(2)`.

Secure an approved effective governance version (do not modify placeholder 9001 or activate future 9002 silently), achieved GM source, authenticated reviewer directory, case authorization, immutable draft-linked snapshot revision, decision status codes and SQL constraints. Only then review a small additive migration, build submit/review APIs and test with an authorized SQL Server environment.

To run safe local tests from `backend/`: `python -m pytest tests -q` in your installed Python 3.13 environment; live SQL Server tests remain opt-in. Do not run database write tests or treat skipped tests as successful integration.
