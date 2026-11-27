# Step 6G pending backend execution guide

Use Python 3.13 and installed backend dependencies in your Windows environment. Run `python -m pytest tests -q` from `backend/` for the offline suite. The workspace tests ran with Python 3.12; the Windows Python 3.13 and live SQL Server results need separate verification. Do not enable live database-writing tests automatically.

On an authorized local `PriceTrack_Dev` development instance, first inspect `sys.columns`, `sys.indexes`, `sys.foreign_keys`, `sys.check_constraints` and `sys.default_constraints` for `pt.working_draft`, `pt.pricing_version` and version child/result tables. Confirm saved_at/saved_by/saved_revision types and actual source_draft_id/captured_draft_revision. Before manually testing Save Draft, use an authorized disposable editable Pricing Case and do not overwrite historical submitted/approved records. The Save Draft endpoint will return 409 if its runtime column contract fails.

Verify the financial-result NOT NULL requirements and agreed status contract before reviewing snapshot inserts. Confirm active approved governance, reviewer permissions, leadership mappings and audit/outbox constraints before implementing submission/decision flows. Do not activate 9002 or use 9001 as a shortcut.
