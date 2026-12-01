/*
  local_dev_master_cost_rate_synthetic_proposal.sql — DEPRECATED combined script.

  Use instead (standalone; no shared session variables across GO batches):
    local_dev_master_cost_rate_synthetic_preview.sql  — read-only
    local_dev_master_cost_rate_synthetic_apply.sql  — set @CONFIRM_APPLY = 1 in THIS file only

  Root cause of zero inserts: a combined script used GO plus a second
  DECLARE @CONFIRM_APPLY bit = 0 in the APPLY batch, so changing the flag in
  PREVIEW had no effect and the INSERT block was silently skipped.
*/
PRINT N'Open local_dev_master_cost_rate_synthetic_preview.sql or _apply.sql — this stub does not execute data changes.';
