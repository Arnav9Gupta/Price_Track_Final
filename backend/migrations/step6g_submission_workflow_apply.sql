-- APPLY: authorize only Provisional -> Submitted under ASCII PTSUBMIT CONTEXT_INFO (128-byte padded).
SET XACT_ABORT ON;

DECLARE @CONFIRM_APPLY bit = 0;

IF @CONFIRM_APPLY = 0
BEGIN
    RAISERROR(N'Set @CONFIRM_APPLY = 1 after reviewing step6g_submission_workflow_preview.sql', 16, 1);
    RETURN;
END;

IF DB_NAME() <> N'PriceTrack_Dev'
    THROW 51020, N'Wrong database for Step 6G submission workflow', 1;

IF OBJECT_ID(N'pt.TR_version_status_guard', N'TR') IS NULL
    THROW 51022, N'Missing pt.TR_version_status_guard — inspect catalog before applying', 1;

IF OBJECT_ID(N'pt.TR_version_immutable_inputs', N'TR') IS NULL
    THROW 51023, N'Missing pt.TR_version_immutable_inputs — do not proceed', 1;

BEGIN TRY
    BEGIN TRANSACTION;

    EXEC(N'ALTER TRIGGER pt.TR_version_status_guard ON pt.pricing_version AFTER UPDATE AS
    BEGIN
        SET NOCOUNT ON;

        DECLARE @SubmitContext VARBINARY(128) =
            CONVERT(VARBINARY(128), CONVERT(VARCHAR(8), ''PTSUBMIT'') + REPLICATE(CHAR(0), 120));

        IF EXISTS (
            SELECT 1
            FROM inserted AS i
            INNER JOIN deleted AS d ON d.version_id = i.version_id
            WHERE d.version_status = N''Provisional''
              AND i.version_status <> d.version_status
              AND NOT (
                  i.version_status = N''Submitted''
                  AND CONTEXT_INFO() IS NOT NULL
                  AND CONTEXT_INFO() = @SubmitContext
              )
        )
        BEGIN
            THROW 51010, N''Provisional promotion not authorized.'', 1;
        END
    END');

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;

SELECT N'Step 6G submission workflow applied' AS migration_status,
       N'Provisional->Submitted only with padded ASCII PTSUBMIT CONTEXT_INFO' AS trigger_semantics;