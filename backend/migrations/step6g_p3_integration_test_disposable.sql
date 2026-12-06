/*
  step6g_p3_integration_test_disposable.sql
  P3 SQL Server integration tests — DISPOSABLE COPY ONLY.

  *** NEVER RUN ON PriceTrack_Dev ***

  Prerequisites:
    1. Restore PriceTrack_Dev backup as PriceTrack_P3_Integration_Test (separate files).
    2. Apply step6g_p3 on copy: @AllowDisposableIntegrationTarget = 1, @CONFIRM_APPLY = 1.

  Defaults: @CONFIRM_RUN = 0 (summary only). @CONFIRM_RUN = 1 runs mandatory tests.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;

DECLARE @CONFIRM_RUN bit = 0;
DECLARE @AllowedDb nvarchar(128) = N'PriceTrack_P3_Integration_Test';

/* Mandatory Opportunity 07 blocked Provisional V1 fixture (from restored copy) */
DECLARE @FixtureCaseId uniqueidentifier = 'db782c22-9dfd-5746-9a6b-ef1ed00ef714';
DECLARE @FixtureVersionId uniqueidentifier = '3BE140B0-3F04-48D7-BEAA-74BCA3849BEB';
DECLARE @FixtureDraftId uniqueidentifier = NULL;

DECLARE @ExpResource int = 2;
DECLARE @ExpAdditionalCost int = 1;
DECLARE @ExpProvisionalResult int = 1;
DECLARE @ExpCola int = 0;
DECLARE @ExpApprovalRequest int = 0;
DECLARE @ExpNotification int = 0;
DECLARE @ExpFinancialResult int = 0;
DECLARE @ExpSupersedingVersion int = 0;

IF OBJECT_ID(N'tempdb..#IntegrationResults') IS NOT NULL
    DROP TABLE #IntegrationResults;

CREATE TABLE #IntegrationResults (
    test_id int IDENTITY(1, 1) NOT NULL PRIMARY KEY,
    category nvarchar(32) NOT NULL,
    test_name nvarchar(128) NOT NULL,
    disposition nvarchar(8) NOT NULL,
    mandatory bit NOT NULL DEFAULT 1,
    detail nvarchar(4000) NULL
);

DECLARE @Detail nvarchar(4000);

IF DB_NAME() = N'PriceTrack_Dev'
    THROW 59300, N'Integration tests must not run on PriceTrack_Dev.', 1;

IF @CONFIRM_RUN = 1 AND DB_NAME() <> @AllowedDb
    THROW 59301, N'Mandatory integration requires database PriceTrack_P3_Integration_Test.', 1;

INSERT INTO #IntegrationResults (category, test_name, disposition, mandatory, detail)
VALUES (N'environment', N'target_database', N'PASS', 0, DB_NAME());

/* --- Required P3 objects --- */
DECLARE @ReqObjects TABLE (name sysname NOT NULL, type_code char(2) NOT NULL);
INSERT INTO @ReqObjects (name, type_code)
VALUES
    (N'fn_p3_abandon_contract_active', N'FN'),
    (N'fn_provisional_snapshot_incomplete', N'FN'),
    (N'fn_pt_abandon_session_authorized', N'FN'),
    (N'sp_abandon_unsubmitted_provisional_capture', N'P');

INSERT INTO #IntegrationResults (category, test_name, disposition, mandatory, detail)
SELECT N'p3_objects', N'required_' + r.name,
       CASE WHEN OBJECT_ID(N'pt.' + r.name, r.type_code) IS NULL THEN N'FAIL' ELSE N'PASS' END,
       1,
       N'type=' + r.type_code
FROM @ReqObjects AS r;

/* Contract active (dynamic SQL) */
IF OBJECT_ID(N'pt.fn_p3_abandon_contract_active', N'FN') IS NULL
    INSERT INTO #IntegrationResults
    VALUES (N'p3_contract', N'contract_active', N'FAIL', 1, N'fn_p3_abandon_contract_active missing');
ELSE
BEGIN
    DECLARE @ContractActive bit;
    EXEC sys.sp_executesql
        N'SELECT @a = pt.fn_p3_abandon_contract_active()',
        N'@a bit OUTPUT',
        @a = @ContractActive OUTPUT;
    INSERT INTO #IntegrationResults
    VALUES (
        N'p3_contract', N'contract_active',
        CASE WHEN @ContractActive = 1 THEN N'PASS' ELSE N'FAIL' END,
        1, N'fn_p3_abandon_contract_active()=' + COALESCE(CAST(@ContractActive AS nvarchar(1)), N'null')
    );
END;

/* --- JSON fixture tests (dynamic SQL only when function exists) --- */
IF OBJECT_ID(N'pt.fn_provisional_snapshot_incomplete', N'FN') IS NULL
    INSERT INTO #IntegrationResults
    VALUES (N'fn_fixtures', N'fn_provisional_snapshot_incomplete', N'FAIL', 1, N'function missing');
ELSE
BEGIN
    DECLARE @FnTests TABLE (test_name nvarchar(64), expected bit, actual bit NULL, pass bit NULL);

    INSERT INTO @FnTests (test_name, expected, actual)
    SELECT N'complete_zero_totals', 0,
           pt.fn_provisional_snapshot_incomplete(
               N'{"provisional_total_revenue":"0","provisional_total_cost":"0"}', N'[]')
    UNION ALL
    SELECT N'legacy_blocked_status', 1,
           pt.fn_provisional_snapshot_incomplete(
               N'{"status":"blocked","preview_available":false}', N'[]')
    UNION ALL
    SELECT N'ambiguous_unknown_shape', 0,
           pt.fn_provisional_snapshot_incomplete(N'{"unknown_field":true}', N'[]');

    UPDATE @FnTests SET pass = CASE WHEN actual = expected THEN 1 ELSE 0 END;

    INSERT INTO #IntegrationResults (category, test_name, disposition, mandatory, detail)
    SELECT N'fn_fixtures', test_name,
           CASE WHEN pass = 1 THEN N'PASS' ELSE N'FAIL' END, 1,
           N'expected=' + CAST(expected AS nvarchar(1)) + N' actual=' + CAST(actual AS nvarchar(1))
    FROM @FnTests;
END;

IF @CONFIRM_RUN = 0
BEGIN
    SELECT * FROM #IntegrationResults ORDER BY test_id;
    SELECT N'Set @CONFIRM_RUN = 1 for mandatory SQL integration tests.' AS status;
    RETURN;
END;

/* --- Resolve fixture --- */
SELECT @FixtureDraftId = pv.source_draft_id
FROM pt.pricing_version AS pv
WHERE pv.version_id = @FixtureVersionId
  AND pv.case_id = @FixtureCaseId;

IF @FixtureDraftId IS NULL
BEGIN
    INSERT INTO #IntegrationResults
    VALUES (N'fixture', N'opportunity_07_version', N'FAIL', 1, N'Fixture version/case not found on disposable copy');
    GOTO FinalSummary;
END;

/* Dependency counts */
DECLARE @CntResource int, @CntCost int, @CntVpr int, @CntCola int, @CntAr int, @CntNe int, @CntVfr int, @CntSuper int, @CntCeVid int;
SELECT @CntResource = COUNT(*) FROM pt.version_resource WHERE version_id = @FixtureVersionId;
SELECT @CntCost = COUNT(*) FROM pt.version_additional_cost WHERE version_id = @FixtureVersionId;
SELECT @CntVpr = COUNT(*) FROM pt.version_provisional_result WHERE version_id = @FixtureVersionId;
SELECT @CntCola = CASE WHEN OBJECT_ID(N'pt.version_cola', N'U') IS NULL THEN 0
    ELSE (SELECT COUNT(*) FROM pt.version_cola WHERE version_id = @FixtureVersionId) END;
SELECT @CntAr = (SELECT COUNT(*) FROM pt.approval_request WHERE version_id = @FixtureVersionId);
SELECT @CntNe = CASE WHEN OBJECT_ID(N'pt.notification_event', N'U') IS NULL THEN 0
    ELSE (SELECT COUNT(*) FROM pt.notification_event WHERE version_id = @FixtureVersionId) END;
SELECT @CntVfr = (SELECT COUNT(*) FROM pt.version_financial_result WHERE version_id = @FixtureVersionId);
SELECT @CntSuper = CASE WHEN COL_LENGTH(N'pt.pricing_version', N'supersedes_version_id') IS NULL THEN 0
    ELSE (SELECT COUNT(*) FROM pt.pricing_version WHERE supersedes_version_id = @FixtureVersionId) END;
SELECT @CntCeVid = CASE
    WHEN OBJECT_ID(N'pt.case_event', N'U') IS NULL OR COL_LENGTH(N'pt.case_event', N'version_id') IS NULL THEN 0
    ELSE (SELECT COUNT(*) FROM pt.case_event WHERE version_id = @FixtureVersionId) END;

DECLARE @FixtureOk bit = CASE
    WHEN @CntResource = @ExpResource AND @CntCost = @ExpAdditionalCost AND @CntVpr = @ExpProvisionalResult
     AND @CntCola = @ExpCola AND @CntAr = @ExpApprovalRequest AND @CntNe = @ExpNotification
     AND @CntVfr = @ExpFinancialResult AND @CntSuper = @ExpSupersedingVersion
     AND @CntCeVid = 0
    THEN 1 ELSE 0 END;

SET @Detail = CONCAT(
    N'resource=', @CntResource, N' cost=', @CntCost, N' vpr=', @CntVpr,
    N' cola=', @CntCola, N' approval=', @CntAr, N' notification=', @CntNe,
    N' fin_result=', @CntVfr, N' superseding=', @CntSuper, N' case_event.version_id=', @CntCeVid
);
INSERT INTO #IntegrationResults
VALUES (N'fixture', N'dependency_counts', CASE WHEN @FixtureOk = 1 THEN N'PASS' ELSE N'FAIL' END, 1, @Detail);

DECLARE @FixtureIncomplete bit = 0;
IF OBJECT_ID(N'pt.fn_provisional_snapshot_incomplete', N'FN') IS NOT NULL
BEGIN
    DECLARE @PreviewJson nvarchar(max), @BlockersJson nvarchar(max);
    SELECT @PreviewJson = preview_json, @BlockersJson = blockers_json
    FROM pt.version_provisional_result WHERE version_id = @FixtureVersionId;
    EXEC sys.sp_executesql
        N'SELECT @o = pt.fn_provisional_snapshot_incomplete(@p, @b)',
        N'@p nvarchar(max), @b nvarchar(max), @o bit OUTPUT',
        @p = @PreviewJson, @b = @BlockersJson, @o = @FixtureIncomplete OUTPUT;
END;

INSERT INTO #IntegrationResults
VALUES (
    N'fixture', N'abandon_eligible_incomplete',
    CASE WHEN @FixtureIncomplete = 1 THEN N'PASS' ELSE N'FAIL' END, 1,
    N'fn_provisional_snapshot_incomplete must return 1 for blocked Opp07 V1'
);

IF @FixtureOk = 0 OR @FixtureIncomplete = 0
    GOTO FinalSummary;

/* Baseline payload hash */
DECLARE @BaselinePreviewHash varbinary(32), @BaselineBlockersHash varbinary(32);
SELECT @BaselinePreviewHash = HASHBYTES(N'SHA2_256', CAST(preview_json AS nvarchar(max)))
FROM pt.version_provisional_result WHERE version_id = @FixtureVersionId;
SELECT @BaselineBlockersHash = HASHBYTES(N'SHA2_256', CAST(blockers_json AS nvarchar(max)))
FROM pt.version_provisional_result WHERE version_id = @FixtureVersionId;

/* 3a SP without transaction */
BEGIN TRY
    EXEC pt.sp_abandon_unsubmitted_provisional_capture
        @version_id = @FixtureVersionId, @case_id = @FixtureCaseId, @source_draft_id = @FixtureDraftId;
    INSERT INTO #IntegrationResults VALUES (N'authorization', N'sp_without_transaction', N'FAIL', 1, N'No error');
END TRY
BEGIN CATCH
    INSERT INTO #IntegrationResults VALUES (
        N'authorization', N'sp_without_transaction',
        CASE WHEN ERROR_NUMBER() = 59208 THEN N'PASS' ELSE N'FAIL' END, 1,
        CAST(ERROR_NUMBER() AS nvarchar(10)) + N': ' + ERROR_MESSAGE()
    );
END CATCH;

/* Clear session context */
EXEC sp_set_session_context @key = N'pt_allow_provisional_abandon', @value = 0, @read_only = 0;

/* Unauthorized DELETE (expect exactly 51011) */
BEGIN TRY
    BEGIN TRANSACTION;
    DELETE FROM pt.version_provisional_result WHERE version_id = @FixtureVersionId;
    ROLLBACK TRANSACTION;
    INSERT INTO #IntegrationResults VALUES (N'authorization', N'unauthorized_delete_cleared_context', N'FAIL', 1, N'Delete succeeded');
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    INSERT INTO #IntegrationResults VALUES (
        N'authorization', N'unauthorized_delete_cleared_context',
        CASE WHEN ERROR_NUMBER() = 51011 THEN N'PASS' ELSE N'FAIL' END, 1,
        CAST(ERROR_NUMBER() AS nvarchar(10)) + N': ' + ERROR_MESSAGE()
    );
END CATCH;

/* Session context: zero and invalid must not authorize */
BEGIN TRY
    BEGIN TRANSACTION;
    EXEC sp_set_session_context @key = N'pt_allow_provisional_abandon', @value = 0, @read_only = 0;
    DELETE FROM pt.version_provisional_result WHERE version_id = @FixtureVersionId;
    ROLLBACK TRANSACTION;
    INSERT INTO #IntegrationResults VALUES (N'authorization', N'session_context_zero', N'FAIL', 1, N'Delete succeeded');
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    INSERT INTO #IntegrationResults VALUES (
        N'authorization', N'session_context_zero',
        CASE WHEN ERROR_NUMBER() = 51011 THEN N'PASS' ELSE N'FAIL' END, 1,
        CAST(ERROR_NUMBER() AS nvarchar(10))
    );
END CATCH;

BEGIN TRY
    BEGIN TRANSACTION;
    EXEC sp_set_session_context @key = N'pt_allow_provisional_abandon', @value = 2, @read_only = 0;
    DELETE FROM pt.version_provisional_result WHERE version_id = @FixtureVersionId;
    ROLLBACK TRANSACTION;
    INSERT INTO #IntegrationResults VALUES (N'authorization', N'session_context_non_one', N'FAIL', 1, N'Delete succeeded');
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    INSERT INTO #IntegrationResults VALUES (
        N'authorization', N'session_context_non_one',
        CASE WHEN ERROR_NUMBER() = 51011 THEN N'PASS' ELSE N'FAIL' END, 1,
        CAST(ERROR_NUMBER() AS nvarchar(10))
    );
END CATCH;

EXEC sp_set_session_context @key = N'pt_allow_provisional_abandon', @value = NULL, @read_only = 0;

BEGIN TRY
    BEGIN TRANSACTION;
    DELETE FROM pt.version_provisional_result WHERE version_id = @FixtureVersionId;
    ROLLBACK TRANSACTION;
    INSERT INTO #IntegrationResults VALUES (N'authorization', N'session_context_null', N'FAIL', 1, N'Delete succeeded');
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    INSERT INTO #IntegrationResults VALUES (
        N'authorization', N'session_context_null',
        CASE WHEN ERROR_NUMBER() = 51011 THEN N'PASS' ELSE N'FAIL' END, 1,
        CAST(ERROR_NUMBER() AS nvarchar(10))
    );
END CATCH;

/* Immutable UPDATE */
BEGIN TRY
    BEGIN TRANSACTION;
    UPDATE pt.version_provisional_result SET blockers_json = N'[]' WHERE version_id = @FixtureVersionId;
    ROLLBACK TRANSACTION;
    INSERT INTO #IntegrationResults VALUES (N'authorization', N'immutable_update', N'FAIL', 1, N'Update succeeded');
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    INSERT INTO #IntegrationResults VALUES (
        N'authorization', N'immutable_update',
        CASE WHEN ERROR_NUMBER() = 51011 THEN N'PASS' ELSE N'FAIL' END, 1,
        CAST(ERROR_NUMBER() AS nvarchar(10))
    );
END CATCH;

/* Historical Submitted/Approved delete guard */
DECLARE @HistoricalVersion uniqueidentifier =
    (SELECT TOP (1) version_id FROM pt.pricing_version
     WHERE case_id = @FixtureCaseId AND version_status IN (N'Submitted', N'Approved')
     ORDER BY version_number);

IF @HistoricalVersion IS NULL
    INSERT INTO #IntegrationResults
    VALUES (N'authorization', N'historical_version_delete_denied', N'SKIP', 0, N'No Submitted/Approved version on case');
ELSE
BEGIN
    BEGIN TRY
        BEGIN TRANSACTION;
        EXEC sp_set_session_context @key = N'pt_allow_provisional_abandon', @value = 1, @read_only = 0;
        DELETE FROM pt.pricing_version WHERE version_id = @HistoricalVersion;
        ROLLBACK TRANSACTION;
        INSERT INTO #IntegrationResults VALUES (N'authorization', N'historical_version_delete_denied', N'FAIL', 1, N'Delete succeeded');
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        EXEC sp_set_session_context @key = N'pt_allow_provisional_abandon', @value = 0, @read_only = 0;
        INSERT INTO #IntegrationResults VALUES (
            N'authorization', N'historical_version_delete_denied',
            CASE WHEN ERROR_NUMBER() IN (59204, 59205, 51011) THEN N'PASS' ELSE N'FAIL' END, 0,
            CAST(ERROR_NUMBER() AS nvarchar(10))
        );
    END CATCH;
END;

/* Complete snapshot denied at SP (synthetic: use random ids -> 59202/59203, not abandon) */
BEGIN TRY
    BEGIN TRANSACTION;
    EXEC pt.sp_abandon_unsubmitted_provisional_capture
        @version_id = '00000000-0000-0000-0000-000000000099',
        @case_id = @FixtureCaseId,
        @source_draft_id = @FixtureDraftId;
    ROLLBACK TRANSACTION;
    INSERT INTO #IntegrationResults VALUES (N'authorization', N'complete_or_ineligible_sp_denied', N'FAIL', 1, N'No error');
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    INSERT INTO #IntegrationResults VALUES (
        N'authorization', N'complete_or_ineligible_sp_denied',
        CASE WHEN ERROR_NUMBER() IN (59202, 59203) THEN N'PASS' ELSE N'FAIL' END, 1,
        CAST(ERROR_NUMBER() AS nvarchar(10))
    );
END CATCH;

/* Authorized abandon: rows absent before rollback; fully restored after rollback */
BEGIN TRY
    BEGIN TRANSACTION;
    EXEC pt.sp_abandon_unsubmitted_provisional_capture
        @version_id = @FixtureVersionId,
        @case_id = @FixtureCaseId,
        @source_draft_id = @FixtureDraftId;

    IF EXISTS (SELECT 1 FROM pt.pricing_version WHERE version_id = @FixtureVersionId)
        THROW 59310, N'Expected pricing_version absent after abandon before rollback', 1;
    IF (SELECT COUNT(*) FROM pt.version_resource WHERE version_id = @FixtureVersionId) <> 0
        THROW 59311, N'Expected version_resource count 0 after abandon', 1;
    IF (SELECT COUNT(*) FROM pt.version_additional_cost WHERE version_id = @FixtureVersionId) <> 0
        THROW 59312, N'Expected version_additional_cost count 0 after abandon', 1;
    IF (SELECT COUNT(*) FROM pt.version_provisional_result WHERE version_id = @FixtureVersionId) <> 0
        THROW 59313, N'Expected version_provisional_result count 0 after abandon', 1;

    ROLLBACK TRANSACTION;

    IF NOT EXISTS (SELECT 1 FROM pt.pricing_version WHERE version_id = @FixtureVersionId)
        THROW 59314, N'pricing_version not restored after rollback', 1;
    IF (SELECT COUNT(*) FROM pt.version_resource WHERE version_id = @FixtureVersionId) <> @ExpResource
        THROW 59315, N'version_resource count mismatch after rollback', 1;
    IF (SELECT COUNT(*) FROM pt.version_additional_cost WHERE version_id = @FixtureVersionId) <> @ExpAdditionalCost
        THROW 59316, N'version_additional_cost count mismatch after rollback', 1;
    IF (SELECT COUNT(*) FROM pt.version_provisional_result WHERE version_id = @FixtureVersionId) <> @ExpProvisionalResult
        THROW 59317, N'version_provisional_result count mismatch after rollback', 1;

    DECLARE @RestoredPreviewHash varbinary(32), @RestoredBlockersHash varbinary(32);
    SELECT @RestoredPreviewHash = HASHBYTES(N'SHA2_256', CAST(preview_json AS nvarchar(max)))
    FROM pt.version_provisional_result WHERE version_id = @FixtureVersionId;
    SELECT @RestoredBlockersHash = HASHBYTES(N'SHA2_256', CAST(blockers_json AS nvarchar(max)))
    FROM pt.version_provisional_result WHERE version_id = @FixtureVersionId;

    IF @RestoredPreviewHash <> @BaselinePreviewHash OR @RestoredBlockersHash <> @BaselineBlockersHash
        THROW 59318, N'Financial snapshot payload hash mismatch after rollback', 1;

    INSERT INTO #IntegrationResults
    VALUES (N'recovery', N'abandon_then_rollback_restores_children', N'PASS', 1, N'counts and payload hashes match');
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    INSERT INTO #IntegrationResults VALUES (
        N'recovery', N'abandon_then_rollback_restores_children', N'FAIL', 1,
        CAST(ERROR_NUMBER() AS nvarchar(10)) + N': ' + ERROR_MESSAGE()
    );
END CATCH;

/* Caller transaction failure after abandon rolls back deletions */
BEGIN TRY
    BEGIN TRANSACTION;
    EXEC pt.sp_abandon_unsubmitted_provisional_capture
        @version_id = @FixtureVersionId, @case_id = @FixtureCaseId, @source_draft_id = @FixtureDraftId;
    THROW 59319, N'Simulated failure after abandon within caller transaction', 1;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    IF NOT EXISTS (SELECT 1 FROM pt.pricing_version WHERE version_id = @FixtureVersionId)
        INSERT INTO #IntegrationResults VALUES (N'recovery', N'caller_failure_rolls_back_abandon', N'FAIL', 1, N'Row missing after rollback');
    ELSE IF (SELECT COUNT(*) FROM pt.version_resource WHERE version_id = @FixtureVersionId) <> @ExpResource
        INSERT INTO #IntegrationResults VALUES (N'recovery', N'caller_failure_rolls_back_abandon', N'FAIL', 1, N'resource count');
    ELSE
        INSERT INTO #IntegrationResults VALUES (N'recovery', N'caller_failure_rolls_back_abandon', N'PASS', 1, N'Header and children restored');
END CATCH;

/* FIN-03 and application-level (manual on disposable copy) */
INSERT INTO #IntegrationResults (category, test_name, disposition, mandatory, detail)
VALUES
    (N'fin03', N'dry_run_no_writes', N'SKIP', 0,
     N'Run local_dev_working_draft_fin03_assumptions_apply.sql @Execute=0 @AllowDisposableIntegrationTarget=1 on copy'),
    (N'fin03', N'apply_and_rollback', N'SKIP', 0,
     N'Run FIN-03 apply/rollback with @AllowDisposableIntegrationTarget=1; verify OUTPUT-marked backup rows'),
    (N'app_level', N'physical_v1_recapture_submit', N'SKIP', 0,
     N'Manual: Live API submit on disposable copy — V1, approval request, ProvisionalCaptureAbandoned in details_json only (no case_event.version_id FK), notifications');

FinalSummary:

SELECT N'=== INTEGRATION RESULTS ===' AS section;
SELECT * FROM #IntegrationResults ORDER BY test_id;

DECLARE @Pass int = (SELECT COUNT(*) FROM #IntegrationResults WHERE disposition = N'PASS');
DECLARE @Fail int = (SELECT COUNT(*) FROM #IntegrationResults WHERE disposition = N'FAIL');
DECLARE @Skip int = (SELECT COUNT(*) FROM #IntegrationResults WHERE disposition = N'SKIP');
DECLARE @MandatoryFail int = (SELECT COUNT(*) FROM #IntegrationResults WHERE disposition = N'FAIL' AND mandatory = 1);
DECLARE @MandatorySkip int = (SELECT COUNT(*) FROM #IntegrationResults WHERE disposition = N'SKIP' AND mandatory = 1);

SELECT @Pass AS pass_count, @Fail AS fail_count, @Skip AS skip_count,
       @MandatoryFail AS mandatory_fail_count, @MandatorySkip AS mandatory_skip_count;

IF @CONFIRM_RUN = 1 AND (@MandatoryFail > 0 OR @MandatorySkip > 0 OR @Fail > 0)
    THROW 59399, N'P3 integration overall: FAIL (see #IntegrationResults). Mandatory FAIL/SKIP not allowed for PASS.', 1;

SELECT CASE WHEN @CONFIRM_RUN = 1 AND @Fail = 0 THEN N'OVERALL PASS (SQL integration)' ELSE N'Preview complete' END AS overall_status;