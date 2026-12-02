/*
  APPLY — create pt.vertical_gm_ratio (idempotent).
*/
SET NOCOUNT ON;
DECLARE @CONFIRM_APPLY bit = 0;
IF DB_NAME() <> N'PriceTrack_Dev' THROW 60000, N'PriceTrack_Dev only.', 1;
SELECT @CONFIRM_APPLY AS confirm_apply_flag;
IF @CONFIRM_APPLY = 0 BEGIN SELECT N'No changes' AS transaction_status; RETURN; END;
BEGIN TRY
    BEGIN TRANSACTION;
    IF OBJECT_ID(N'pt.vertical_gm_ratio', N'U') IS NULL
    CREATE TABLE pt.vertical_gm_ratio (
        vertical_gm_ratio_id UNIQUEIDENTIFIER NOT NULL
            CONSTRAINT DF_vertical_gm_ratio_id DEFAULT (NEWSEQUENTIALID()),
        project_vertical NVARCHAR(128) NOT NULL,
        onshore_gm_ratio DECIMAL(19, 6) NULL,
        offshore_gm_ratio DECIMAL(19, 6) NULL,
        overall_gm_ratio DECIMAL(19, 6) NULL,
        updated_at DATETIME2(3) NOT NULL CONSTRAINT DF_vertical_gm_updated DEFAULT (SYSUTCDATETIME()),
        updated_by UNIQUEIDENTIFIER NULL,
        CONSTRAINT PK_vertical_gm_ratio PRIMARY KEY (vertical_gm_ratio_id),
        CONSTRAINT UQ_vertical_gm_vertical UNIQUE (project_vertical)
    );
    COMMIT TRANSACTION;
    SELECT N'Committed' AS transaction_status;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;