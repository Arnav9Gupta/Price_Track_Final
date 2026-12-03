-- APPLY: GM inclusivity columns + governance version 9003 (4 bands, 9 Sequential approvers). Preserves 9001/9002.
SET XACT_ABORT ON;

DECLARE @CONFIRM_APPLY bit = 0;

IF @CONFIRM_APPLY = 0
BEGIN
    RAISERROR(N'Set @CONFIRM_APPLY = 1 after reviewing step6g_governance_activation_preview.sql', 16, 1);
    RETURN;
END;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 51030, N'Wrong database for governance activation', 1;

IF OBJECT_ID(N'pt.governance_version', N'U') IS NULL
    THROW 51031, N'Missing pt.governance_version', 1;

IF COL_LENGTH(N'pt.governance_version', N'configured_by') IS NULL
    THROW 51032, N'pt.governance_version.configured_by is required', 1;

IF COL_LENGTH(N'pt.governance_version', N'created_at') IS NULL
    THROW 51033, N'pt.governance_version.created_at is required', 1;

IF COL_LENGTH(N'pt.governance_band_approver', N'band_approver_id') IS NULL
    THROW 51034, N'pt.governance_band_approver.band_approver_id is required', 1;

DECLARE @ExpectedGov9003 uniqueidentifier = CAST(N'A3F29E70-8726-4000-9003-000000000003' AS uniqueidentifier);
DECLARE @Gov9003 uniqueidentifier = @ExpectedGov9003;
DECLARE @BandLow uniqueidentifier = CAST(N'B3F29E70-5170-41EE-8F9D-000000000001' AS uniqueidentifier);
DECLARE @BandMidHigh uniqueidentifier = CAST(N'B3F29E70-858C-4C26-A553-000000000002' AS uniqueidentifier);
DECLARE @BandMidLow uniqueidentifier = CAST(N'B3F29E70-9C6F-4C10-B190-000000000003' AS uniqueidentifier);
DECLARE @BandLarge uniqueidentifier = CAST(N'B3F29E70-8A1D-47D1-B5AA-000000000004' AS uniqueidentifier);
DECLARE @ActivatedAt datetime2 = SYSUTCDATETIME();
DECLARE @ConfiguredBy uniqueidentifier;
DECLARE @ConfiguredByEmail nvarchar(256);
DECLARE @bandDml nvarchar(max);
DECLARE @LegacyBandRows int;
DECLARE @LegacyApproverRows int;
DECLARE @LegacyGovVersionRows int;
DECLARE @ValidationMsg nvarchar(4000);

SELECT @LegacyGovVersionRows = COUNT(*) FROM pt.governance_version WHERE version_number IN (9001, 9002);

SELECT @LegacyBandRows = COUNT(*)
FROM pt.governance_band AS gb
INNER JOIN pt.governance_version AS gv ON gv.governance_version_id = gb.governance_version_id
WHERE gv.version_number IN (9001, 9002);

SELECT @LegacyApproverRows = COUNT(*)
FROM pt.governance_band_approver AS ga
INNER JOIN pt.governance_band AS gb ON gb.band_id = ga.band_id
INNER JOIN pt.governance_version AS gv ON gv.governance_version_id = gb.governance_version_id
WHERE gv.version_number IN (9001, 9002);

/* Resolve configured_by before any DML (prior governance author, else local Admin persona). */
SELECT TOP (1) @ConfiguredBy = gv.configured_by,
             @ConfiguredByEmail = u.email
FROM pt.governance_version AS gv
INNER JOIN dbo.auth_users AS u ON u.id = gv.configured_by
WHERE gv.version_number IN (9001, 9002)
  AND u.status = N'active'
ORDER BY gv.version_number DESC;

IF @ConfiguredBy IS NULL
BEGIN
    SELECT TOP (1) @ConfiguredBy = u.id, @ConfiguredByEmail = u.email
    FROM dbo.auth_users AS u
    INNER JOIN dbo.user_roles AS ur
        ON ur.user_id = u.id AND ur.is_active = 1 AND ur.role = N'admin'
    WHERE u.status = N'active'
      AND LOWER(u.email) = N'asha.verma@example.com';
END;

IF @ConfiguredBy IS NULL
BEGIN
    IF (SELECT COUNT(DISTINCT u.id)
        FROM dbo.auth_users AS u
        INNER JOIN dbo.user_roles AS ur
            ON ur.user_id = u.id AND ur.is_active = 1 AND ur.role = N'admin'
        WHERE u.status = N'active') <> 1
    BEGIN
        SET @ValidationMsg = N'Unable to resolve a unique configured_by Admin user. Inspect step6g governance PREVIEW configured_by_candidate.';
        THROW 51035, @ValidationMsg, 1;
    END;

    SELECT TOP (1) @ConfiguredBy = u.id, @ConfiguredByEmail = u.email
    FROM dbo.auth_users AS u
    INNER JOIN dbo.user_roles AS ur
        ON ur.user_id = u.id AND ur.is_active = 1 AND ur.role = N'admin'
    WHERE u.status = N'active'
    ORDER BY u.email;
END;

IF @ConfiguredBy IS NULL
BEGIN
    THROW 51036, N'configured_by could not be resolved. Grant active admin role to Asha Verma (asha.verma@example.com) or seed governance users.', 1;
END;

IF EXISTS (SELECT 1 FROM pt.governance_version WHERE version_number = 9003)
BEGIN
    SELECT @Gov9003 = governance_version_id
    FROM pt.governance_version
    WHERE version_number = 9003;

    IF @Gov9003 <> @ExpectedGov9003
    BEGIN
        SET @ValidationMsg = CONCAT(
            N'Version 9003 already exists with unexpected governance_version_id. Expected ',
            CONVERT(nvarchar(36), @ExpectedGov9003),
            N', found ',
            CONVERT(nvarchar(36), @Gov9003),
            N'. Manual review required before APPLY.'
        );
        THROW 51037, @ValidationMsg, 1;
    END;
END;

BEGIN TRY
    BEGIN TRANSACTION;

    IF COL_LENGTH(N'pt.governance_band', N'gm_min_inclusive') IS NULL
        ALTER TABLE pt.governance_band ADD gm_min_inclusive bit NULL;
    IF COL_LENGTH(N'pt.governance_band', N'gm_max_inclusive') IS NULL
        ALTER TABLE pt.governance_band ADD gm_max_inclusive bit NULL;

    IF NOT EXISTS (SELECT 1 FROM pt.governance_version WHERE version_number = 9003)
    BEGIN
        INSERT INTO pt.governance_version (
            governance_version_id, version_number, effective_from, effective_to,
            configured_by, created_at, change_reason
        )
        VALUES (
            @Gov9003, 9003, @ActivatedAt, NULL,
            @ConfiguredBy, @ActivatedAt,
            N'Step 6G live approval matrix activation (version 9003)'
        );
    END
    ELSE IF EXISTS (
        SELECT 1 FROM pt.governance_version
        WHERE version_number = 9003 AND configured_by IS NULL
    )
    BEGIN
        THROW 51038, N'Existing version 9003 row is missing configured_by. Repair manually; APPLY will not patch historical rows.', 1;
    END;

    IF NOT EXISTS (SELECT 1 FROM pt.governance_band WHERE governance_version_id = @Gov9003 AND band_id = @BandLow)
    BEGIN
        SET @bandDml = N'
            INSERT INTO pt.governance_band (
                band_id, governance_version_id, revenue_min, revenue_max,
                min_inclusive, max_inclusive, gm_min, gm_max,
                gm_min_inclusive, gm_max_inclusive, priority
            )
            VALUES (
                @BandLow, @Gov9003, NULL, 250000, 1, 0, NULL, NULL, NULL, NULL, 1
            );';
        EXEC sys.sp_executesql @bandDml,
            N'@BandLow uniqueidentifier, @Gov9003 uniqueidentifier',
            @BandLow = @BandLow, @Gov9003 = @Gov9003;
    END;

    IF NOT EXISTS (SELECT 1 FROM pt.governance_band WHERE governance_version_id = @Gov9003 AND band_id = @BandMidHigh)
    BEGIN
        SET @bandDml = N'
            INSERT INTO pt.governance_band (
                band_id, governance_version_id, revenue_min, revenue_max,
                min_inclusive, max_inclusive, gm_min, gm_max,
                gm_min_inclusive, gm_max_inclusive, priority
            )
            VALUES (
                @BandMidHigh, @Gov9003, 250000, 1000000, 1, 1, 0.5, NULL, 0, NULL, 2
            );';
        EXEC sys.sp_executesql @bandDml,
            N'@BandMidHigh uniqueidentifier, @Gov9003 uniqueidentifier',
            @BandMidHigh = @BandMidHigh, @Gov9003 = @Gov9003;
    END;

    IF NOT EXISTS (SELECT 1 FROM pt.governance_band WHERE governance_version_id = @Gov9003 AND band_id = @BandMidLow)
    BEGIN
        SET @bandDml = N'
            INSERT INTO pt.governance_band (
                band_id, governance_version_id, revenue_min, revenue_max,
                min_inclusive, max_inclusive, gm_min, gm_max,
                gm_min_inclusive, gm_max_inclusive, priority
            )
            VALUES (
                @BandMidLow, @Gov9003, 250000, 1000000, 1, 1, NULL, 0.5, NULL, 1, 3
            );';
        EXEC sys.sp_executesql @bandDml,
            N'@BandMidLow uniqueidentifier, @Gov9003 uniqueidentifier',
            @BandMidLow = @BandMidLow, @Gov9003 = @Gov9003;
    END;

    IF NOT EXISTS (SELECT 1 FROM pt.governance_band WHERE governance_version_id = @Gov9003 AND band_id = @BandLarge)
    BEGIN
        SET @bandDml = N'
            INSERT INTO pt.governance_band (
                band_id, governance_version_id, revenue_min, revenue_max,
                min_inclusive, max_inclusive, gm_min, gm_max,
                gm_min_inclusive, gm_max_inclusive, priority
            )
            VALUES (
                @BandLarge, @Gov9003, 1000000, NULL, 0, 1, NULL, NULL, NULL, NULL, 4
            );';
        EXEC sys.sp_executesql @bandDml,
            N'@BandLarge uniqueidentifier, @Gov9003 uniqueidentifier',
            @BandLarge = @BandLarge, @Gov9003 = @Gov9003;
    END;

    IF OBJECT_ID(N'tempdb..#gov_plan') IS NOT NULL DROP TABLE #gov_plan;
    CREATE TABLE #gov_plan (band_id uniqueidentifier NOT NULL, seq int NOT NULL, role_key nvarchar(64) NOT NULL);
    INSERT INTO #gov_plan (band_id, seq, role_key) VALUES
        (@BandLow, 1, N'sales_lead'),
        (@BandMidHigh, 1, N'bu_head'),
        (@BandMidHigh, 2, N'sales_lead'),
        (@BandMidLow, 1, N'bu_head'),
        (@BandMidLow, 2, N'sales_lead'),
        (@BandMidLow, 3, N'evp'),
        (@BandLarge, 1, N'bu_head'),
        (@BandLarge, 2, N'sales_lead'),
        (@BandLarge, 3, N'evp');

    INSERT INTO pt.governance_band_approver (
        band_approver_id, band_id, sequence_number, approver_role_key, approval_mode
    )
    SELECT NEWID(), p.band_id, p.seq, p.role_key, N'Sequential'
    FROM #gov_plan AS p
    WHERE NOT EXISTS (
        SELECT 1 FROM pt.governance_band_approver AS ga
        WHERE ga.band_id = p.band_id AND ga.sequence_number = p.seq
    );

    /* --- Pre-commit validation (rolls back on failure) --- */
    IF (SELECT COUNT(*) FROM pt.governance_version WHERE version_number = 9003) <> 1
        THROW 51043, N'Validation failed: expected exactly one governance version 9003.', 1;

    IF (SELECT governance_version_id FROM pt.governance_version WHERE version_number = 9003) <> @ExpectedGov9003
        THROW 51044, N'Validation failed: governance_version_id mismatch for version 9003.', 1;

    IF (SELECT COUNT(*) FROM pt.governance_band WHERE governance_version_id = @Gov9003) <> 4
        THROW 51045, N'Validation failed: expected exactly four bands on version 9003.', 1;

    SET @bandDml = N'
        IF NOT EXISTS (
            SELECT 1 FROM pt.governance_band
            WHERE governance_version_id = @Gov9003 AND band_id = @BandLow
              AND revenue_max = 250000 AND min_inclusive = 1 AND max_inclusive = 0 AND priority = 1
        )
            THROW 51039, N''Validation failed: band below $250,000 threshold incorrect.'', 1;

        IF NOT EXISTS (
            SELECT 1 FROM pt.governance_band
            WHERE governance_version_id = @Gov9003 AND band_id = @BandMidHigh
              AND revenue_min = 250000 AND revenue_max = 1000000
              AND min_inclusive = 1 AND max_inclusive = 1
              AND gm_min = 0.5 AND gm_min_inclusive = 0 AND priority = 2
        )
            THROW 51040, N''Validation failed: middle band GM > 50% threshold incorrect.'', 1;

        IF NOT EXISTS (
            SELECT 1 FROM pt.governance_band
            WHERE governance_version_id = @Gov9003 AND band_id = @BandMidLow
              AND revenue_min = 250000 AND revenue_max = 1000000
              AND min_inclusive = 1 AND max_inclusive = 1
              AND gm_max = 0.5 AND gm_max_inclusive = 1 AND priority = 3
        )
            THROW 51041, N''Validation failed: middle band GM ≤ 50% threshold incorrect.'', 1;

        IF NOT EXISTS (
            SELECT 1 FROM pt.governance_band
            WHERE governance_version_id = @Gov9003 AND band_id = @BandLarge
              AND revenue_min = 1000000 AND min_inclusive = 0 AND max_inclusive = 1 AND priority = 4
        )
            THROW 51042, N''Validation failed: band above $1,000,000 threshold incorrect.'', 1;';
    EXEC sys.sp_executesql @bandDml,
        N'@Gov9003 uniqueidentifier, @BandLow uniqueidentifier, @BandMidHigh uniqueidentifier, @BandMidLow uniqueidentifier, @BandLarge uniqueidentifier',
        @Gov9003 = @Gov9003,
        @BandLow = @BandLow,
        @BandMidHigh = @BandMidHigh,
        @BandMidLow = @BandMidLow,
        @BandLarge = @BandLarge;

    IF (SELECT COUNT(*)
        FROM pt.governance_band_approver AS ga
        INNER JOIN pt.governance_band AS gb ON gb.band_id = ga.band_id
        WHERE gb.governance_version_id = @Gov9003) <> 9
        THROW 51046, N'Validation failed: expected exactly nine approver rows on version 9003.', 1;

    IF EXISTS (
        SELECT 1
        FROM pt.governance_band_approver AS ga
        INNER JOIN pt.governance_band AS gb ON gb.band_id = ga.band_id
        WHERE gb.governance_version_id = @Gov9003
          AND (
              ga.approval_mode <> N'Sequential'
              OR ga.approver_role_key NOT IN (N'sales_lead', N'bu_head', N'evp')
          )
    )
        THROW 51047, N'Validation failed: approver role keys or approval_mode incorrect.', 1;

    IF EXISTS (
        SELECT p.band_id, p.seq, p.role_key
        FROM #gov_plan AS p
        EXCEPT
        SELECT ga.band_id, ga.sequence_number, ga.approver_role_key
        FROM pt.governance_band_approver AS ga
        INNER JOIN pt.governance_band AS gb ON gb.band_id = ga.band_id
        WHERE gb.governance_version_id = @Gov9003
    )
        THROW 51048, N'Validation failed: approver sequence does not match required matrix.', 1;

    IF (SELECT COUNT(*)
        FROM pt.governance_version AS gv
        WHERE gv.effective_from <= SYSUTCDATETIME()
          AND (gv.effective_to IS NULL OR gv.effective_to > SYSUTCDATETIME())
          AND gv.version_number <> 9001
          AND EXISTS (
              SELECT 1 FROM pt.governance_band AS gb
              WHERE gb.governance_version_id = gv.governance_version_id
          )) <> 1
        THROW 51049, N'Validation failed: expected exactly one active governance configuration with bands.', 1;

    IF NOT EXISTS (
        SELECT 1
        FROM pt.governance_version AS gv
        WHERE gv.version_number = 9003
          AND gv.effective_from <= SYSUTCDATETIME()
          AND (gv.effective_to IS NULL OR gv.effective_to > SYSUTCDATETIME())
          AND EXISTS (
              SELECT 1 FROM pt.governance_band AS gb
              WHERE gb.governance_version_id = gv.governance_version_id
          )
    )
        THROW 51050, N'Validation failed: version 9003 is not the sole active banded configuration.', 1;

    IF (SELECT COUNT(*) FROM pt.governance_version WHERE version_number IN (9001, 9002)) <> @LegacyGovVersionRows
        THROW 51051, N'Validation failed: historical governance version rows were modified.', 1;

    IF (SELECT COUNT(*)
        FROM pt.governance_band AS gb
        INNER JOIN pt.governance_version AS gv ON gv.governance_version_id = gb.governance_version_id
        WHERE gv.version_number IN (9001, 9002)) <> @LegacyBandRows
        THROW 51052, N'Validation failed: historical governance band rows were modified.', 1;

    IF (SELECT COUNT(*)
        FROM pt.governance_band_approver AS ga
        INNER JOIN pt.governance_band AS gb ON gb.band_id = ga.band_id
        INNER JOIN pt.governance_version AS gv ON gv.governance_version_id = gb.governance_version_id
        WHERE gv.version_number IN (9001, 9002)) <> @LegacyApproverRows
        THROW 51053, N'Validation failed: historical governance approver rows were modified.', 1;

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;

SELECT N'Governance activation applied' AS migration_status,
       CONVERT(nvarchar(36), @ExpectedGov9003) AS expected_governance_version_id,
       (SELECT effective_from FROM pt.governance_version WHERE version_number = 9003) AS governance_9003_effective_from_utc,
       @ConfiguredByEmail AS configured_by_email,
       (SELECT COUNT(*) FROM pt.governance_band WHERE governance_version_id = @ExpectedGov9003) AS band_count,
       (SELECT COUNT(*)
        FROM pt.governance_band_approver AS ga
        INNER JOIN pt.governance_band AS gb ON gb.band_id = ga.band_id
        WHERE gb.governance_version_id = @ExpectedGov9003) AS approver_count,
       (SELECT COUNT(*)
        FROM pt.governance_version AS gv
        WHERE gv.effective_from <= SYSUTCDATETIME()
          AND (gv.effective_to IS NULL OR gv.effective_to > SYSUTCDATETIME())
          AND gv.version_number <> 9001) AS active_version_count,
       @LegacyBandRows AS preserved_legacy_band_rows,
       @LegacyApproverRows AS preserved_legacy_approver_rows;