/*
  step6g_p3_abandon_unsubmitted_provisional_apply.sql
  Authorized abandon of unsubmitted incomplete Provisional captures only.

  Contract verification: pt.fn_p3_abandon_contract_active() = 1
  Execution path:        pt.sp_abandon_unsubmitted_provisional_capture (EXECUTE only; no table DELETE grants)

  REVIEW ONLY until @CONFIRM_APPLY = 1.
*/
SET XACT_ABORT ON;

DECLARE @AllowDisposableIntegrationTarget bit = 0; /* TEST ONLY: allow PriceTrack_P3_Integration_Test */

IF NOT (
    DB_NAME() = N'PriceTrack_Dev'
    OR (
        @AllowDisposableIntegrationTarget = 1
        AND DB_NAME() = N'PriceTrack_P3_Integration_Test'
    )
)
BEGIN
    THROW 59201, N'Wrong database for Step 6G-P3 abandon contract (PriceTrack_Dev or integration copy only).', 1;
END;

DECLARE @CONFIRM_APPLY bit = 0;

IF @CONFIRM_APPLY = 0
BEGIN
    SELECT N'Preview only. Set @CONFIRM_APPLY = 1 to deploy P3 abandon contract.' AS status;
    RETURN;
END;

BEGIN TRY
    BEGIN TRANSACTION;

    EXEC(N'
    CREATE OR ALTER FUNCTION pt.fn_pt_abandon_session_authorized()
    RETURNS bit
    AS
    BEGIN
        DECLARE @ctx nvarchar(32) = CAST(SESSION_CONTEXT(N''pt_allow_provisional_abandon'') AS nvarchar(32));
        IF @ctx IS NULL
            RETURN 0;
        DECLARE @flag int = TRY_CONVERT(int, @ctx);
        IF @flag IS NULL OR @flag <> 1
            RETURN 0;
        RETURN 1;
    END');

    EXEC(N'
    CREATE OR ALTER FUNCTION pt.fn_provisional_snapshot_incomplete (
        @preview_json nvarchar(max),
        @blockers_json nvarchar(max)
    )
    RETURNS bit
    AS
    BEGIN
        /*
          1 = confirmed blocked / incomplete (abandon eligible).
          0 = complete OR ambiguous / unsupported (do not abandon — fail closed).
        */
        IF @blockers_json IS NOT NULL AND ISJSON(@blockers_json) <> 1
            RETURN 0;

        IF @blockers_json IS NOT NULL AND ISJSON(@blockers_json) = 1
        BEGIN
            IF EXISTS (
                SELECT 1
                FROM OPENJSON(@blockers_json) AS j
                WHERE NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(max), j.[value]))), N'''') IS NOT NULL
            )
                RETURN 1;
        END;

        IF @preview_json IS NULL
            RETURN 1;

        IF ISJSON(@preview_json) <> 1
            RETURN 1;

        IF LOWER(ISNULL(JSON_VALUE(@preview_json, ''$.status''), N'''')) = N''blocked''
            RETURN 1;

        IF LOWER(ISNULL(JSON_VALUE(@preview_json, ''$.preview_available''), N'''')) = N''false''
            RETURN 1;

        IF ISJSON(JSON_QUERY(@preview_json, ''$.blockers'')) = 1
           AND EXISTS (
                SELECT 1
                FROM OPENJSON(JSON_QUERY(@preview_json, ''$.blockers'')) AS pb
                WHERE NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(max), pb.[value]))), N'''') IS NOT NULL
           )
            RETURN 1;

        DECLARE @rev nvarchar(128) = COALESCE(
            JSON_VALUE(@preview_json, ''$.provisional_total_revenue''),
            JSON_VALUE(@preview_json, ''$.total_revenue''),
            JSON_VALUE(@preview_json, ''$.financial_preview.provisional_total_revenue''),
            JSON_VALUE(@preview_json, ''$.financial_preview.total_revenue'')
        );
        DECLARE @cost nvarchar(128) = COALESCE(
            JSON_VALUE(@preview_json, ''$.provisional_total_cost''),
            JSON_VALUE(@preview_json, ''$.total_cost''),
            JSON_VALUE(@preview_json, ''$.financial_preview.provisional_total_cost''),
            JSON_VALUE(@preview_json, ''$.financial_preview.total_cost'')
        );

        IF TRY_CONVERT(decimal(38, 10), @rev) IS NOT NULL
           AND TRY_CONVERT(decimal(38, 10), @cost) IS NOT NULL
            RETURN 0;

        IF JSON_VALUE(@preview_json, ''$.provisional_total_revenue'') IS NOT NULL
           OR JSON_VALUE(@preview_json, ''$.total_revenue'') IS NOT NULL
           OR JSON_VALUE(@preview_json, ''$.financial_preview'') IS NOT NULL
           OR JSON_VALUE(@preview_json, ''$.regions'') IS NOT NULL
           OR JSON_VALUE(@preview_json, ''$.provisional_regions'') IS NOT NULL
            RETURN 1;

        RETURN 0;
    END');

    EXEC(N'
    CREATE OR ALTER FUNCTION pt.fn_p3_abandon_contract_active()
    RETURNS bit
    AS
    BEGIN
        IF OBJECT_ID(N''pt.fn_provisional_snapshot_incomplete'', N''FN'') IS NULL
            RETURN 0;
        IF OBJECT_ID(N''pt.fn_pt_abandon_session_authorized'', N''FN'') IS NULL
            RETURN 0;
        IF OBJECT_ID(N''pt.sp_abandon_unsubmitted_provisional_capture'', N''P'') IS NULL
            RETURN 0;
        IF OBJECT_ID(N''pt.TR_version_provisional_result_guard'', N''TR'') IS NULL
            RETURN 0;
        IF OBJECT_ID(N''pt.TR_pricing_version_delete_guard'', N''TR'') IS NULL
            RETURN 0;

        IF EXISTS (
            SELECT 1
            FROM sys.triggers
            WHERE parent_id = OBJECT_ID(N''pt.version_provisional_result'')
              AND name = N''TR_version_provisional_result_guard''
              AND is_disabled = 1
        )
            RETURN 0;

        IF EXISTS (
            SELECT 1
            FROM sys.triggers
            WHERE parent_id = OBJECT_ID(N''pt.pricing_version'')
              AND name = N''TR_pricing_version_delete_guard''
              AND is_disabled = 1
        )
            RETURN 0;

        DECLARE @def nvarchar(max) = OBJECT_DEFINITION(OBJECT_ID(N''pt.TR_version_provisional_result_guard''));
        IF @def IS NULL OR @def NOT LIKE N''%P3_CONTRACT_V2%''
            RETURN 0;

        DECLARE @deldef nvarchar(max) = OBJECT_DEFINITION(OBJECT_ID(N''pt.TR_pricing_version_delete_guard''));
        IF @deldef IS NULL OR @deldef NOT LIKE N''%P3_CONTRACT_V2%''
            RETURN 0;

        RETURN 1;
    END');

    EXEC(N'
    CREATE OR ALTER TRIGGER pt.TR_version_provisional_result_guard
    ON pt.version_provisional_result AFTER INSERT, UPDATE, DELETE AS
    BEGIN
      SET NOCOUNT ON;
      /* P3_CONTRACT_V2 — DELETE-only authorized abandon; UPDATE always immutable (51011). */

      IF EXISTS (SELECT 1 FROM inserted)
      BEGIN
        IF EXISTS (SELECT 1 FROM deleted)
          THROW 51011, N''Finalized provisional result is immutable'', 1;

        IF EXISTS (
            SELECT 1
            FROM inserted AS i
            INNER JOIN pt.pricing_version AS v ON v.version_id = i.version_id
            WHERE v.version_status <> N''Provisional''
        )
          THROW 51012, N''Blocked result requires a provisional version'', 1;

        RETURN;
      END;

      IF EXISTS (SELECT 1 FROM deleted)
      BEGIN
        IF pt.fn_pt_abandon_session_authorized() <> 1
          THROW 51011, N''Finalized provisional result is immutable'', 1;

        IF EXISTS (
            SELECT 1
            FROM deleted AS d
            INNER JOIN pt.pricing_version AS v ON v.version_id = d.version_id
            WHERE v.version_status <> N''Provisional''
               OR v.submitted_at IS NOT NULL
               OR EXISTS (SELECT 1 FROM pt.approval_request AS ar WHERE ar.version_id = v.version_id)
               OR EXISTS (SELECT 1 FROM pt.approval_step AS s
                          INNER JOIN pt.approval_request AS ar ON ar.approval_request_id = s.approval_request_id
                          WHERE ar.version_id = v.version_id)
               OR EXISTS (SELECT 1 FROM pt.version_financial_result AS fr WHERE fr.version_id = v.version_id)
               OR pt.fn_provisional_snapshot_incomplete(d.preview_json, d.blockers_json) = 0
        )
          THROW 59202, N''Abandon denied: version is not an unsubmitted incomplete provisional capture'', 1;

        IF OBJECT_ID(N''pt.notification_event'', N''U'') IS NOT NULL
           AND EXISTS (
            SELECT 1
            FROM deleted AS d
            INNER JOIN pt.notification_event AS ne ON ne.version_id = d.version_id
        )
          THROW 59206, N''Abandon denied: downstream notification dependency exists'', 1;

        RETURN;
      END;
    END');

    EXEC(N'
    CREATE OR ALTER TRIGGER pt.TR_pricing_version_delete_guard
    ON pt.pricing_version AFTER DELETE AS
    BEGIN
      SET NOCOUNT ON;
      /* P3_CONTRACT_V2 */
      IF NOT EXISTS (SELECT 1 FROM deleted)
        RETURN;

      IF pt.fn_pt_abandon_session_authorized() <> 1
        THROW 59205, N''pricing_version delete is not permitted'', 1;

      IF EXISTS (
          SELECT 1
          FROM deleted AS d
          WHERE d.version_status <> N''Provisional''
             OR d.submitted_at IS NOT NULL
             OR EXISTS (SELECT 1 FROM pt.approval_request AS ar WHERE ar.version_id = d.version_id)
             OR EXISTS (SELECT 1 FROM pt.version_financial_result AS fr WHERE fr.version_id = d.version_id)
      )
        THROW 59204, N''Abandon denied: pricing_version delete not eligible'', 1;
    END');

    EXEC(N'
    CREATE OR ALTER PROCEDURE pt.sp_abandon_unsubmitted_provisional_capture
        @version_id uniqueidentifier,
        @case_id uniqueidentifier,
        @source_draft_id uniqueidentifier
    AS
    BEGIN
        SET NOCOUNT ON;
        SET XACT_ABORT ON;

        IF pt.fn_p3_abandon_contract_active() <> 1
            THROW 59207, N''P3 abandon contract is not active'', 1;

        IF @@TRANCOUNT = 0 OR XACT_STATE() <> 1
            THROW 59208, N''Abandon procedure requires an active committable caller-owned transaction'', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM pt.pricing_version AS pv WITH (UPDLOCK, HOLDLOCK)
            WHERE pv.version_id = @version_id
              AND pv.case_id = @case_id
              AND pv.source_draft_id = @source_draft_id
              AND pv.version_status = N''Provisional''
              AND pv.submitted_at IS NULL
              AND NOT EXISTS (SELECT 1 FROM pt.approval_request ar WHERE ar.version_id = pv.version_id)
              AND NOT EXISTS (
                  SELECT 1 FROM pt.approval_step s
                  INNER JOIN pt.approval_request ar ON ar.approval_request_id = s.approval_request_id
                  WHERE ar.version_id = pv.version_id
              )
              AND NOT EXISTS (SELECT 1 FROM pt.version_financial_result fr WHERE fr.version_id = pv.version_id)
              AND NOT EXISTS (
                  SELECT 1 FROM pt.pricing_version AS superseder
                  WHERE superseder.supersedes_version_id = pv.version_id
              )
        )
            THROW 59202, N''Abandon denied: version is not an unsubmitted provisional capture'', 1;

        IF NOT EXISTS (
            SELECT 1
            FROM pt.version_provisional_result AS vpr WITH (UPDLOCK, HOLDLOCK)
            WHERE vpr.version_id = @version_id
              AND pt.fn_provisional_snapshot_incomplete(vpr.preview_json, vpr.blockers_json) = 1
        )
            THROW 59203, N''Abandon denied: provisional snapshot is complete or requires manual review'', 1;

        IF OBJECT_ID(N''pt.notification_event'', N''U'') IS NOT NULL
           AND EXISTS (SELECT 1 FROM pt.notification_event ne WHERE ne.version_id = @version_id)
            THROW 59206, N''Abandon denied: downstream notification dependency exists'', 1;

        IF OBJECT_ID(N''pt.case_event'', N''U'') IS NOT NULL
           AND COL_LENGTH(N''pt.case_event'', N''version_id'') IS NOT NULL
           AND EXISTS (SELECT 1 FROM pt.case_event ce WHERE ce.version_id = @version_id)
            THROW 59209, N''Abandon denied: case_event rows reference this version_id'', 1;

        EXEC sp_set_session_context @key=N''pt_allow_provisional_abandon'', @value=1, @read_only=0;

        BEGIN TRY
            IF OBJECT_ID(N''pt.version_cola'', N''U'') IS NOT NULL
                DELETE FROM pt.version_cola WHERE version_id = @version_id;

            DELETE FROM pt.version_provisional_result WHERE version_id = @version_id;
            DELETE FROM pt.version_resource WHERE version_id = @version_id;
            DELETE FROM pt.version_additional_cost WHERE version_id = @version_id;
            DELETE FROM pt.pricing_version
            WHERE version_id = @version_id AND case_id = @case_id AND source_draft_id = @source_draft_id;
        END TRY
        BEGIN CATCH
            EXEC sp_set_session_context @key=N''pt_allow_provisional_abandon'', @value=0, @read_only=0;
            THROW;
        END CATCH;

        EXEC sp_set_session_context @key=N''pt_allow_provisional_abandon'', @value=0, @read_only=0;
    END');

    COMMIT TRANSACTION;

    DECLARE @ContractActiveAfterApply bit = 0;
    IF OBJECT_ID(N'pt.fn_p3_abandon_contract_active', N'FN') IS NOT NULL
        EXEC sys.sp_executesql
            N'SELECT @a = pt.fn_p3_abandon_contract_active()',
            N'@a bit OUTPUT',
            @a = @ContractActiveAfterApply OUTPUT;

    SELECT N'P3 abandon contract applied.' AS status, @ContractActiveAfterApply AS contract_active;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;