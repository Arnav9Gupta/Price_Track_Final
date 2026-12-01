import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(import.meta.dirname, '..');
const fragment = fs.readFileSync(path.join(root, 'migrations/_seed_values_fragment.txt'), 'utf8').trim();
const grid = fs.readFileSync(path.join(root, 'migrations/_master_grid_fragment.txt'), 'utf8').trim();
const meta = JSON.parse(fs.readFileSync(path.join(root, 'migrations/_master_seed_meta.json'), 'utf8'));

const mappingBlock = meta.mapping_doc
  .split('\n')
  .map((line) => `  ${line}`)
  .join('\n');

const previewSql = `/*
  local_dev_master_cost_rate_synthetic_preview.sql
  READ-ONLY — PriceTrack_Dev synthetic Pricing Master proposal (no INSERT/UPDATE/DELETE).

  Live roster: 2 x 4 x 3 x 4 = 96 combinations; ${meta.insertable} insertable rates; ${meta.missing.length} missing references.
${mappingBlock}

  Next step: local_dev_master_cost_rate_synthetic_apply.sql (set @CONFIRM_APPLY = 1 there only).
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

IF OBJECT_ID(N'pt.master_cost_rate', N'U') IS NULL
BEGIN
    SELECT N'pt.master_cost_rate missing — run local_dev_admin_edit_schema.sql' AS blocker;
    RETURN;
END;

PRINT N'=== PREVIEW — Live 96-combination grid (read-only) ===';

DECLARE @grid TABLE (
    delivery_side NVARCHAR(12) NOT NULL,
    category_snapshot NVARCHAR(128) NOT NULL,
    role_ref NVARCHAR(128) NOT NULL,
    experience_snapshot NVARCHAR(128) NOT NULL,
    synthetic_ref_cost DECIMAL(19, 6) NULL,
    prototype_mapping NVARCHAR(256) NOT NULL,
    PRIMARY KEY (delivery_side, category_snapshot, role_ref, experience_snapshot)
);

INSERT INTO @grid (delivery_side, category_snapshot, role_ref, experience_snapshot, synthetic_ref_cost, prototype_mapping)
VALUES
${grid};

SELECT COUNT_BIG(*) AS live_grid_rows FROM @grid;
SELECT delivery_side, COUNT_BIG(*) AS combination_count FROM @grid GROUP BY delivery_side ORDER BY delivery_side;

SELECT
    delivery_side,
    category_snapshot,
    role_ref,
    experience_snapshot,
    synthetic_ref_cost,
    prototype_mapping
FROM @grid
WHERE synthetic_ref_cost IS NULL
ORDER BY delivery_side, category_snapshot, role_ref, experience_snapshot;

DECLARE @proposed TABLE (
    delivery_side NVARCHAR(12) NOT NULL,
    category_snapshot NVARCHAR(128) NOT NULL,
    role_ref NVARCHAR(128) NOT NULL,
    experience_snapshot NVARCHAR(128) NOT NULL,
    cost_per_hour DECIMAL(19, 6) NOT NULL,
    PRIMARY KEY (delivery_side, category_snapshot, role_ref, experience_snapshot)
);

INSERT INTO @proposed (delivery_side, category_snapshot, role_ref, experience_snapshot, cost_per_hour)
VALUES
${fragment};

SELECT COUNT_BIG(*) AS proposed_insert_rows FROM @proposed;
SELECT COUNT_BIG(*) AS existing_master_rows FROM pt.master_cost_rate;

SELECT p.delivery_side, p.category_snapshot, p.role_ref, p.experience_snapshot, p.cost_per_hour
FROM @proposed AS p
WHERE EXISTS (
    SELECT 1 FROM pt.master_cost_rate AS m
    WHERE m.delivery_side = p.delivery_side
      AND m.category_snapshot = p.category_snapshot
      AND m.role_ref = p.role_ref
      AND m.experience_snapshot = p.experience_snapshot
)
ORDER BY p.delivery_side, p.category_snapshot;

SELECT p.delivery_side, p.category_snapshot, p.role_ref, p.experience_snapshot, p.cost_per_hour
FROM @proposed AS p
WHERE NOT EXISTS (
    SELECT 1 FROM pt.master_cost_rate AS m
    WHERE m.delivery_side = p.delivery_side
      AND m.category_snapshot = p.category_snapshot
      AND m.role_ref = p.role_ref
      AND m.experience_snapshot = p.experience_snapshot
)
ORDER BY p.delivery_side, p.category_snapshot;

SELECT
    N'Run local_dev_master_cost_rate_synthetic_apply.sql and set @CONFIRM_APPLY = 1 to persist rows' AS next_step;
`;

const applySql = `/*
  local_dev_master_cost_rate_synthetic_apply.sql
  STANDALONE APPLY — does not depend on preview script session state.

  Set @CONFIRM_APPLY = 1 below to insert ${meta.insertable} synthetic rates (idempotent).
  ${meta.insertable} = 44 Onshore + 43 Offshore expected on first successful apply.
${mappingBlock}
*/
SET NOCOUNT ON;

/* ========== CHANGE THIS FLAG IN THIS FILE ONLY ========== */
DECLARE @CONFIRM_APPLY bit = 0;
/* ======================================================== */

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

IF OBJECT_ID(N'pt.master_cost_rate', N'U') IS NULL
BEGIN
    SELECT N'pt.master_cost_rate missing — run local_dev_admin_edit_schema.sql' AS blocker;
    RETURN;
END;

PRINT N'=== APPLY — synthetic master cost rates ===';
SELECT @CONFIRM_APPLY AS confirm_apply_flag;
SELECT CASE WHEN @CONFIRM_APPLY = 1 THEN N'APPLY branch will run' ELSE N'APPLY skipped — set @CONFIRM_APPLY = 1 in this file' END AS apply_status;

SELECT COUNT_BIG(*) AS total_master_rates_before FROM pt.master_cost_rate;
SELECT delivery_side, COUNT_BIG(*) AS cnt_before
FROM pt.master_cost_rate
GROUP BY delivery_side
ORDER BY delivery_side;

IF @CONFIRM_APPLY = 0
BEGIN
    SELECT
        N'No changes made' AS transaction_status,
        0 AS rows_inserted,
        (SELECT COUNT_BIG(*) FROM pt.master_cost_rate) AS total_master_rates_after;
    RETURN;
END;

DECLARE @rows_inserted bigint = 0;

BEGIN TRY
    BEGIN TRANSACTION;

    INSERT INTO pt.master_cost_rate (delivery_side, category_snapshot, role_ref, experience_snapshot, cost_per_hour)
    SELECT
        v.delivery_side,
        v.category_snapshot,
        v.role_ref,
        v.experience_snapshot,
        v.cost_per_hour
    FROM (
        VALUES
${fragment}
    ) AS v(delivery_side, category_snapshot, role_ref, experience_snapshot, cost_per_hour)
    WHERE NOT EXISTS (
        SELECT 1
        FROM pt.master_cost_rate AS m
        WHERE m.delivery_side = v.delivery_side
          AND m.category_snapshot = v.category_snapshot
          AND m.role_ref = v.role_ref
          AND m.experience_snapshot = v.experience_snapshot
    );

    SET @rows_inserted = @@ROWCOUNT;

    COMMIT TRANSACTION;

    SELECT
        @rows_inserted AS rows_inserted,
        N'Committed' AS transaction_status;

    SELECT COUNT_BIG(*) AS total_master_rates_after FROM pt.master_cost_rate;
    SELECT delivery_side, COUNT_BIG(*) AS combination_count
    FROM pt.master_cost_rate
    GROUP BY delivery_side
    ORDER BY delivery_side;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    SELECT
        ERROR_NUMBER() AS error_number,
        ERROR_MESSAGE() AS error_message,
        N'Rolled back' AS transaction_status,
        @rows_inserted AS rows_inserted;
    THROW;
END CATCH;
`;

const legacyPointer = `/*
  local_dev_master_cost_rate_synthetic_proposal.sql — DEPRECATED combined script.

  Use instead (standalone; no shared session variables across GO batches):
    local_dev_master_cost_rate_synthetic_preview.sql  — read-only
    local_dev_master_cost_rate_synthetic_apply.sql  — set @CONFIRM_APPLY = 1 in THIS file only

  Root cause of zero inserts: a combined script used GO plus a second
  DECLARE @CONFIRM_APPLY bit = 0 in the APPLY batch, so changing the flag in
  PREVIEW had no effect and the INSERT block was silently skipped.
*/
PRINT N'Open local_dev_master_cost_rate_synthetic_preview.sql or _apply.sql — this stub does not execute data changes.';
`;

fs.writeFileSync(path.join(root, 'migrations/local_dev_master_cost_rate_synthetic_preview.sql'), previewSql, 'utf8');
fs.writeFileSync(path.join(root, 'migrations/local_dev_master_cost_rate_synthetic_apply.sql'), applySql, 'utf8');
fs.writeFileSync(path.join(root, 'migrations/local_dev_master_cost_rate_synthetic_proposal.sql'), legacyPointer, 'utf8');
console.log('wrote preview.sql, apply.sql, proposal stub');