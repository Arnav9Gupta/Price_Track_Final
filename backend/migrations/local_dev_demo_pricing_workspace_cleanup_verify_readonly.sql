/*
  local_dev_demo_pricing_workspace_cleanup_verify_readonly.sql
  READ-ONLY — post-cleanup verification against verified 15-case inventory.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

IF @@TRANCOUNT > 0 OR XACT_STATE() <> 0
BEGIN
    SELECT N'Current session has an open transaction' AS blocker, @@TRANCOUNT AS session_tran_count, XACT_STATE() AS xact_state;
    RETURN;
END;

DECLARE @DemoInventory TABLE (
    proposal_number nvarchar(64) NOT NULL PRIMARY KEY,
    expected_case_id uniqueidentifier NOT NULL,
    inventory_scope nvarchar(32) NOT NULL,
    expected_case_status nvarchar(32) NOT NULL,
    expected_resource_rows int NOT NULL,
    expected_dac_rows int NOT NULL,
    expected_resource_rows_after_cleanup int NOT NULL,
    expected_dac_rows_after_cleanup int NOT NULL
);

INSERT INTO @DemoInventory (
    proposal_number, expected_case_id, inventory_scope, expected_case_status,
    expected_resource_rows, expected_dac_rows, expected_resource_rows_after_cleanup, expected_dac_rows_after_cleanup
)
VALUES
    (N'PT5A-2026-0001', 'E44070B4-C7CD-51A9-BE17-F01816D3C9DA', N'PROTECTED_APPROVED', N'Approved', 8, 7, 8, 7),
    (N'PT5A-2026-0002', 'D6664878-5E84-55B0-9AE3-A640A887A41D', N'PROTECTED_APPROVED', N'Approved', 4, 7, 4, 7),
    (N'PT5A-2026-0003', '4CC647A8-0FF6-574E-9225-2D9235C1BE11', N'CLEANUP_DRAFT', N'Draft', 4, 1, 0, 0),
    (N'PT5A-2026-0004', '25C6BD58-ED05-5F5C-8531-38B113C522F7', N'CLEANUP_DRAFT', N'Draft', 2, 1, 0, 0),
    (N'PT5A-2026-0005', '76D962F2-A15F-5CE4-B508-2C051ECF49ED', N'CLEANUP_DRAFT', N'Draft', 2, 1, 0, 0),
    (N'PT5A-2026-0006', '582C7D3A-75C1-5741-AA25-30C6653C2BA7', N'CLEANUP_DRAFT', N'Draft', 2, 1, 0, 0),
    (N'PT5A-2026-0007', 'DB782C22-9DFD-5746-9A6B-EF1ED00EF714', N'CLEANUP_DRAFT', N'Draft', 3, 1, 0, 0),
    (N'PT5A-2026-0008', 'F78672C8-814E-5492-8E3C-9DD06EE3E4E8', N'CLEANUP_DRAFT', N'Draft', 2, 1, 0, 0),
    (N'PT5A-2026-0009', 'E0A3CAB2-00ED-527D-A932-6831536F5A48', N'CLEANUP_DRAFT', N'Draft', 2, 1, 0, 0),
    (N'PT5A-2026-0010', 'AEE30B7F-C5F1-5A1D-961F-FCE5880AB609', N'CLEANUP_SUBMITTED', N'Submitted', 2, 7, 0, 0),
    (N'PT5A-2026-0011', 'FE1B7EF1-D27E-5274-BB85-1C28481E6239', N'PROTECTED_APPROVED', N'Approved', 2, 7, 2, 7),
    (N'PT5A-2026-0012', '743AA71E-B899-56AF-B1B7-F927277B051C', N'CLEANUP_SUBMITTED', N'Submitted', 2, 1, 0, 0),
    (N'PT5A-2026-0013', '6AB4A07E-C942-59F9-AA86-DA8A13A0BF86', N'PROTECTED_APPROVED', N'Approved', 2, 1, 2, 1),
    (N'PT5A-2026-0014', 'F95A04CE-AD46-555B-A1DE-CF788583EF57', N'CLEANUP_SUBMITTED', N'Submitted', 2, 1, 0, 0),
    (N'PT5A-2026-0015', '1B2F8549-DCE5-55CD-B960-BD0E3A88AE4D', N'CLEANUP_SUBMITTED', N'Submitted', 2, 1, 0, 0);

;WITH measured AS (
    SELECT
        i.proposal_number,
        i.inventory_scope,
        i.expected_case_status,
        pc.case_status AS actual_case_status,
        wd.draft_id,
        wd.draft_status,
        i.expected_resource_rows,
        i.expected_dac_rows,
        i.expected_resource_rows_after_cleanup,
        i.expected_dac_rows_after_cleanup,
        CAST((
            SELECT COUNT_BIG(*) FROM pt.draft_resource AS dr WHERE dr.draft_id = wd.draft_id AND dr.delivery_side = N'Onshore'
        ) AS bigint) AS onshore_rows,
        CAST((
            SELECT COUNT_BIG(*) FROM pt.draft_resource AS dr WHERE dr.draft_id = wd.draft_id AND dr.delivery_side = N'Offshore'
        ) AS bigint) AS offshore_rows,
        CAST((
            SELECT COUNT_BIG(*) FROM pt.draft_resource AS dr WHERE dr.draft_id = wd.draft_id
        ) AS bigint) AS total_resource_rows,
        CAST((
            SELECT COUNT_BIG(*) FROM pt.draft_additional_cost AS dac WHERE dac.draft_id = wd.draft_id
        ) AS bigint) AS dac_rows,
        wd.saved_at,
        wd.saved_revision,
        CAST((
            SELECT COUNT_BIG(*)
            FROM pt.version_resource AS vr
            INNER JOIN pt.pricing_version AS pv ON pv.version_id = vr.version_id
            WHERE pv.case_id = i.expected_case_id
        ) AS bigint) AS version_resource_snapshot_rows,
        CAST((
            SELECT COUNT_BIG(*)
            FROM pt.pricing_version AS pv
            WHERE pv.case_id = i.expected_case_id AND pv.version_number = 1 AND pv.version_status = N'Submitted'
        ) AS bigint) AS v1_submitted_count
    FROM @DemoInventory AS i
    INNER JOIN pt.pricing_case AS pc ON pc.case_id = i.expected_case_id
    LEFT JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
)
SELECT
    proposal_number,
    inventory_scope,
    actual_case_status,
    onshore_rows,
    offshore_rows,
    total_resource_rows,
    dac_rows,
    saved_at,
    saved_revision,
    version_resource_snapshot_rows,
    v1_submitted_count,
    CASE
        WHEN inventory_scope = N'PROTECTED_APPROVED' THEN
            CASE
                WHEN total_resource_rows = expected_resource_rows AND dac_rows = expected_dac_rows THEN N'PASS_PROTECTED_UNCHANGED'
                WHEN total_resource_rows = expected_resource_rows_after_cleanup THEN N'UNEXPECTED_MISMATCH_PROTECTED_DRIFT'
                ELSE N'FAIL_PROTECTED_RESOURCE_OR_DAC_COUNT'
            END
        WHEN inventory_scope IN (N'CLEANUP_DRAFT', N'CLEANUP_SUBMITTED') THEN
            CASE
                WHEN total_resource_rows = expected_resource_rows_after_cleanup
                 AND dac_rows = expected_dac_rows_after_cleanup
                 AND saved_at IS NULL AND saved_revision IS NULL THEN N'PASS_EMPTY_WORKSPACE'
                WHEN total_resource_rows = expected_resource_rows AND dac_rows = expected_dac_rows THEN N'CLEANUP_NOT_YET_APPLIED'
                ELSE N'UNEXPECTED_MISMATCH'
            END
        ELSE N'FAIL_UNKNOWN_SCOPE'
    END AS workspace_verify_status
FROM measured
ORDER BY proposal_number;

PRINT N'=== Historical submitted V1 preserved (submitted cleanup scope) ===';
SELECT
    i.proposal_number,
    pv.version_number,
    pv.version_status,
    (SELECT COUNT_BIG(*) FROM pt.version_resource AS vr WHERE vr.version_id = pv.version_id) AS v1_resource_rows,
    (SELECT COUNT_BIG(*) FROM pt.version_additional_cost AS vac WHERE vac.version_id = pv.version_id) AS v1_additional_cost_rows
FROM @DemoInventory AS i
INNER JOIN pt.pricing_version AS pv ON pv.case_id = i.expected_case_id AND pv.version_number = 1
WHERE i.inventory_scope = N'CLEANUP_SUBMITTED'
ORDER BY i.proposal_number;

PRINT N'=== Master cost (96 rows, valid cost_per_hour) ===';
SELECT COUNT_BIG(*) AS master_cost_row_count FROM pt.master_cost_rate;
SELECT COUNT(*) AS null_cost_per_hour_rows FROM pt.master_cost_rate WHERE cost_per_hour IS NULL;
SELECT CASE WHEN COUNT_BIG(*) = 96 AND SUM(CASE WHEN cost_per_hour IS NULL THEN 1 ELSE 0 END) = 0 THEN N'PASS' ELSE N'FAIL' END AS master_cost_validity
FROM pt.master_cost_rate;

PRINT N'=== Scenario preservation note (0003 has saved snapshots — Apply Scenario may restore prefilled rows) ===';
SELECT i.proposal_number, ps.scenario_name, ps.scenario_kind,
       (SELECT COUNT_BIG(*) FROM pt.scenario_resource AS sr WHERE sr.scenario_id = ps.scenario_id) AS scenario_resource_rows
FROM @DemoInventory AS i
INNER JOIN pt.pricing_scenario AS ps ON ps.case_id = i.expected_case_id AND ps.deleted_at IS NULL
ORDER BY i.proposal_number, ps.scenario_kind;

SELECT @@TRANCOUNT AS session_tran_count, XACT_STATE() AS xact_state;