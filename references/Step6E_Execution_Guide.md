# Step 6E — Execution Guide

Merge backend source/tests while preserving your .env and .venv. From backend PowerShell run `.\.venv\Scripts\python.exe -m pytest tests -q`, leaving all live opt-in flags unset. Start `.\.venv\Scripts\python.exe -m uvicorn price_track.main:app_factory --factory --host 127.0.0.1 --port 8000`. View the new route in /docs. Unconfigured real authentication yields 401; never add a demo bypass. Explicitly approved test dependency overrides remain test-only.

Read-only SSMS verification in PriceTrack_Dev: SELECT draft_id,case_id,hours_per_month FROM pt.working_draft; SELECT draft_id,people,months,billability_pct,effective_cost_rate,effective_price_rate FROM pt.draft_resource. Do not enable database-writing tests without separate approval. Do not interpret status=blocked as a completed financial quote.
