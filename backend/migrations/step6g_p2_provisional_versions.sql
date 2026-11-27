-- REVIEW ONLY. Do not execute without explicit migration approval.
-- Adds a blocked provisional capture contract. Existing financial-result
-- monetary columns remain NOT NULL. No pricing data or governance rows are updated.
SET XACT_ABORT ON;
BEGIN TRY
    BEGIN TRANSACTION;

    IF DB_NAME() <> N'PriceTrack_Dev'
        THROW 51000, 'Wrong database for Step 6G-P2', 1;
    IF OBJECT_ID(N'pt.pricing_version', N'U') IS NULL
       OR OBJECT_ID(N'pt.version_resource', N'U') IS NULL
       OR OBJECT_ID(N'pt.version_additional_cost', N'U') IS NULL
       OR OBJECT_ID(N'pt.version_financial_result', N'U') IS NULL
       OR OBJECT_ID(N'pt.pricing_case', N'U') IS NULL
       OR OBJECT_ID(N'pt.approval_request', N'U') IS NULL
        THROW 51001, 'Required deployed pricing tables are missing', 1;
    IF OBJECT_ID(N'pt.version_provisional_result', N'U') IS NOT NULL
       OR OBJECT_ID(N'pt.CK_version_provisional_state', N'C') IS NOT NULL
       OR OBJECT_ID(N'pt.UX_version_source_revision', N'IX') IS NOT NULL
       OR EXISTS (SELECT 1 FROM sys.triggers WHERE name IN
          (N'TR_version_status_guard',N'TR_version_immutable_inputs',
           N'TR_version_resource_immutable',N'TR_version_cost_immutable',
           N'TR_version_provisional_result_guard',N'TR_approval_request_no_provisional',
           N'TR_version_final_result_no_provisional'))
        THROW 51002, 'P2 objects already exist; inspect for a partial prior migration', 1;

    -- These are the verified deployed type/nullability contracts used by P2.
    IF COL_LENGTH(N'pt.pricing_version',N'source_draft_id') IS NULL
       OR COL_LENGTH(N'pt.pricing_version',N'captured_draft_revision') IS NULL
       OR COL_LENGTH(N'pt.working_draft',N'saved_revision') IS NULL
       OR COL_LENGTH(N'pt.version_financial_result',N'onshore_cost') IS NULL
       OR COL_LENGTH(N'pt.version_financial_result',N'offshore_cost') IS NULL
       OR COL_LENGTH(N'pt.version_financial_result',N'bench_cost') IS NULL
       OR COL_LENGTH(N'pt.version_financial_result',N'additional_cost') IS NULL
       OR COL_LENGTH(N'pt.version_financial_result',N'total_cost') IS NULL
       OR COL_LENGTH(N'pt.version_financial_result',N'total_revenue') IS NULL
        THROW 51003, 'Required source or financial columns are missing', 1;
    IF EXISTS (SELECT 1 FROM sys.columns
               WHERE object_id=OBJECT_ID(N'pt.version_financial_result')
                 AND name IN (N'onshore_cost',N'offshore_cost',N'bench_cost',
                              N'additional_cost',N'total_cost',N'total_revenue')
                 AND (is_nullable=1 OR system_type_id<>106 OR precision<>19 OR scale<>4))
        THROW 51004, 'Financial monetary column contract differs from verified decimal(19,4) NOT NULL', 1;
    IF EXISTS (SELECT 1 FROM pt.pricing_version
               WHERE version_status NOT IN (N'Submitted',N'Approved'))
        THROW 51005, 'Unexpected historical version status; no records were changed', 1;
    IF EXISTS (SELECT 1 FROM sys.indexes
               WHERE object_id=OBJECT_ID(N'pt.pricing_version')
                 AND name=N'UQ_version_case_number')
       AND NOT EXISTS (SELECT 1 FROM sys.indexes i
                       JOIN sys.index_columns ic ON ic.object_id=i.object_id AND ic.index_id=i.index_id
                       JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id
                       WHERE i.object_id=OBJECT_ID(N'pt.pricing_version')
                         AND i.name=N'UQ_version_case_number' AND i.is_unique=1
                         AND c.name=N'version_number')
        THROW 51006, 'Existing version numbering index is unexpected', 1;
    IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys
                   WHERE parent_object_id=OBJECT_ID(N'pt.version_resource')
                     AND referenced_object_id=OBJECT_ID(N'pt.pricing_version'))
       OR NOT EXISTS (SELECT 1 FROM sys.foreign_keys
                      WHERE parent_object_id=OBJECT_ID(N'pt.version_additional_cost')
                        AND referenced_object_id=OBJECT_ID(N'pt.pricing_version'))
       OR NOT EXISTS (SELECT 1 FROM sys.foreign_keys
                      WHERE parent_object_id=OBJECT_ID(N'pt.version_financial_result')
                        AND referenced_object_id=OBJECT_ID(N'pt.pricing_version'))
       OR NOT EXISTS (SELECT 1 FROM sys.foreign_keys
                      WHERE parent_object_id=OBJECT_ID(N'pt.approval_request')
                        AND referenced_object_id=OBJECT_ID(N'pt.pricing_version'))
        THROW 51015, 'Required version child or approval foreign key is missing', 1;

    -- No new submission metadata is fabricated for historical rows.
    ALTER TABLE pt.pricing_version ALTER COLUMN submitted_at datetime2(3) NULL;
    ALTER TABLE pt.pricing_version ALTER COLUMN submitted_by uniqueidentifier NULL;
    ALTER TABLE pt.pricing_version ALTER COLUMN governance_version_id uniqueidentifier NULL;
    ALTER TABLE pt.pricing_version ADD captured_at datetime2(3) NULL,
        captured_by uniqueidentifier NULL;
    ALTER TABLE pt.version_resource ADD source_draft_resource_id uniqueidentifier NULL;

    ALTER TABLE pt.pricing_version WITH CHECK ADD CONSTRAINT CK_version_provisional_state
    CHECK (version_status<>N'Provisional' OR
       (source_draft_id IS NOT NULL AND captured_draft_revision IS NOT NULL
        AND captured_at IS NOT NULL AND captured_by IS NOT NULL
        AND submitted_at IS NULL AND submitted_by IS NULL
        AND governance_version_id IS NULL AND approved_at IS NULL));

    CREATE UNIQUE INDEX UX_version_source_revision
      ON pt.pricing_version(source_draft_id,captured_draft_revision)
      WHERE source_draft_id IS NOT NULL AND captured_draft_revision IS NOT NULL;
    CREATE UNIQUE INDEX UX_version_resource_source
      ON pt.version_resource(version_id,source_draft_resource_id)
      WHERE source_draft_resource_id IS NOT NULL;

    CREATE TABLE pt.version_provisional_result (
      version_id uniqueidentifier NOT NULL CONSTRAINT PK_version_provisional_result PRIMARY KEY,
      financial_status nvarchar(16) NOT NULL,
      blockers_json nvarchar(max) NOT NULL,
      preview_json nvarchar(max) NOT NULL,
      calculation_revision nvarchar(64) NOT NULL,
      captured_at datetime2(3) NOT NULL,
      CONSTRAINT FK_version_provisional_result_version FOREIGN KEY(version_id)
        REFERENCES pt.pricing_version(version_id),
      CONSTRAINT CK_version_provisional_result_status CHECK(financial_status=N'Blocked'),
      CONSTRAINT CK_version_provisional_result_blockers CHECK(ISJSON(blockers_json)=1),
      CONSTRAINT CK_version_provisional_result_preview CHECK(ISJSON(preview_json)=1));

    -- Provisional cannot be promoted until a separately approved submission
    -- workflow defines who may promote it and how the blocked result is resolved.
    EXEC(N'CREATE TRIGGER pt.TR_version_status_guard ON pt.pricing_version AFTER UPDATE AS
    BEGIN
      SET NOCOUNT ON;
      IF EXISTS (SELECT 1 FROM inserted i JOIN deleted d ON d.version_id=i.version_id
                 WHERE d.version_status=N''Provisional''
                   AND i.version_status<>d.version_status)
        THROW 51007, ''Provisional version promotion requires an approved workflow'', 1;
    END');

    -- Compare values, not UPDATE(column), so harmless multi-row updates pass.
    EXEC(N'CREATE TRIGGER pt.TR_version_immutable_inputs ON pt.pricing_version AFTER UPDATE AS
    BEGIN
      SET NOCOUNT ON;
      IF EXISTS (SELECT i.version_id FROM inserted i JOIN deleted d ON d.version_id=i.version_id
        JOIN (SELECT version_id FROM pt.pricing_version WHERE source_draft_id IS NOT NULL) p
          ON p.version_id=i.version_id
        WHERE EXISTS (SELECT i.case_id,i.version_number,i.source_draft_id,
            i.captured_draft_revision,i.captured_at,i.captured_by,i.source_proposal_number,
            i.opportunity_id_snapshot,i.vertical_snapshot,i.currency_code,i.hours_per_month,
            i.bench_loading_pct,i.discount_pct,i.calculation_revision
          EXCEPT SELECT d.case_id,d.version_number,d.source_draft_id,
            d.captured_draft_revision,d.captured_at,d.captured_by,d.source_proposal_number,
            d.opportunity_id_snapshot,d.vertical_snapshot,d.currency_code,d.hours_per_month,
            d.bench_loading_pct,d.discount_pct,d.calculation_revision))
        THROW 51008, ''Captured version inputs are immutable'', 1;
    END');

    -- Child rows may be inserted during capture. Existence of the provisional
    -- result marks finalization; subsequent inserts, updates and deletes fail.
    EXEC(N'CREATE TRIGGER pt.TR_version_resource_immutable ON pt.version_resource
    AFTER INSERT,UPDATE,DELETE AS
    BEGIN
      SET NOCOUNT ON;
      IF EXISTS (SELECT 1 FROM (SELECT version_id FROM inserted UNION SELECT version_id FROM deleted) x
                 JOIN pt.version_provisional_result f ON f.version_id=x.version_id)
        THROW 51009, ''Finalized version resources are immutable'', 1;
    END');
    EXEC(N'CREATE TRIGGER pt.TR_version_cost_immutable ON pt.version_additional_cost
    AFTER INSERT,UPDATE,DELETE AS
    BEGIN
      SET NOCOUNT ON;
      IF EXISTS (SELECT 1 FROM (SELECT version_id FROM inserted UNION SELECT version_id FROM deleted) x
                 JOIN pt.version_provisional_result f ON f.version_id=x.version_id)
        THROW 51010, ''Finalized version costs are immutable'', 1;
    END');

    EXEC(N'CREATE TRIGGER pt.TR_version_provisional_result_guard
    ON pt.version_provisional_result AFTER INSERT,UPDATE,DELETE AS
    BEGIN
      SET NOCOUNT ON;
      IF EXISTS (SELECT 1 FROM deleted)
        THROW 51011, ''Finalized provisional result is immutable'', 1;
      IF EXISTS (SELECT 1 FROM inserted i JOIN pt.pricing_version v ON v.version_id=i.version_id
                 WHERE v.version_status<>N''Provisional'')
        THROW 51012, ''Blocked result requires a provisional version'', 1;
    END');
    EXEC(N'CREATE TRIGGER pt.TR_approval_request_no_provisional
    ON pt.approval_request AFTER INSERT,UPDATE AS
    BEGIN
      SET NOCOUNT ON;
      IF EXISTS (SELECT 1 FROM inserted i JOIN pt.pricing_version v ON v.version_id=i.version_id
                 WHERE v.version_status=N''Provisional'')
        THROW 51013, ''Provisional version cannot enter approval'', 1;
    END');
    EXEC(N'CREATE TRIGGER pt.TR_version_final_result_no_provisional
    ON pt.version_financial_result AFTER INSERT,UPDATE AS
    BEGIN
      SET NOCOUNT ON;
      IF EXISTS (SELECT 1 FROM inserted i JOIN pt.pricing_version v ON v.version_id=i.version_id
                 WHERE v.version_status=N''Provisional'')
        THROW 51014, ''Provisional version cannot receive a final result'', 1;
    END');

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE()<>0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
