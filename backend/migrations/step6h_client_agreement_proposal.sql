-- REVIEW ONLY. Do not execute without explicit migration approval.
-- Proposed durable storage for Step 6H client response, agreement snapshot and history.
-- These objects are NOT present in the verified PriceTrack_Dev contract today.
SET XACT_ABORT ON;
BEGIN TRY
    BEGIN TRANSACTION;

    IF DB_NAME() <> N'PriceTrack_Dev'
        THROW 52000, 'Wrong database for Step 6H proposal', 1;
    IF OBJECT_ID(N'pt.pricing_version', N'U') IS NULL
        THROW 52001, 'Required pricing_version table is missing', 1;
    IF OBJECT_ID(N'pt.client_response', N'U') IS NOT NULL
        OR OBJECT_ID(N'pt.pricing_agreement', N'U') IS NOT NULL
        THROW 52002, 'Step 6H objects already exist', 1;

    CREATE TABLE pt.client_response (
        client_response_id uniqueidentifier NOT NULL
            CONSTRAINT PK_client_response PRIMARY KEY DEFAULT NEWSEQUENTIALID(),
        case_id uniqueidentifier NOT NULL,
        version_id uniqueidentifier NOT NULL,
        response_status nvarchar(32) NOT NULL,
        agreement_reference nvarchar(256) NULL,
        comments nvarchar(2000) NULL,
        recorded_by uniqueidentifier NOT NULL,
        recorded_at datetime2(3) NOT NULL CONSTRAINT DF_client_response_recorded DEFAULT SYSUTCDATETIME(),
        CONSTRAINT FK_client_response_version FOREIGN KEY(version_id)
            REFERENCES pt.pricing_version(version_id),
        CONSTRAINT CK_client_response_status CHECK (response_status IN
            (N'Accepted',N'Rejected',N'ChangesRequested'))
    );
    CREATE UNIQUE INDEX UX_client_response_version
        ON pt.client_response(version_id)
        WHERE response_status=N'Accepted';

    CREATE TABLE pt.pricing_agreement (
        agreement_id uniqueidentifier NOT NULL
            CONSTRAINT PK_pricing_agreement PRIMARY KEY DEFAULT NEWSEQUENTIALID(),
        case_id uniqueidentifier NOT NULL,
        version_id uniqueidentifier NOT NULL,
        client_response_id uniqueidentifier NOT NULL,
        finalized_by uniqueidentifier NOT NULL,
        finalized_at datetime2(3) NOT NULL,
        handoff_status nvarchar(32) NOT NULL CONSTRAINT DF_pricing_agreement_handoff DEFAULT N'Pending',
        CONSTRAINT FK_pricing_agreement_version FOREIGN KEY(version_id)
            REFERENCES pt.pricing_version(version_id),
        CONSTRAINT FK_pricing_agreement_response FOREIGN KEY(client_response_id)
            REFERENCES pt.client_response(client_response_id),
        CONSTRAINT UQ_pricing_agreement_version UNIQUE(version_id)
    );

    CREATE TABLE pt.agreement_financial_snapshot (
        agreement_id uniqueidentifier NOT NULL,
        snapshot_json nvarchar(max) NOT NULL,
        captured_at datetime2(3) NOT NULL,
        CONSTRAINT PK_agreement_financial_snapshot PRIMARY KEY(agreement_id),
        CONSTRAINT FK_agreement_financial_snapshot_agreement FOREIGN KEY(agreement_id)
            REFERENCES pt.pricing_agreement(agreement_id)
    );

    CREATE TABLE pt.agreement_history_event (
        event_id uniqueidentifier NOT NULL
            CONSTRAINT PK_agreement_history_event PRIMARY KEY DEFAULT NEWSEQUENTIALID(),
        agreement_id uniqueidentifier NULL,
        case_id uniqueidentifier NOT NULL,
        version_id uniqueidentifier NOT NULL,
        event_type nvarchar(64) NOT NULL,
        actor_user_id uniqueidentifier NOT NULL,
        event_json nvarchar(max) NOT NULL,
        occurred_at datetime2(3) NOT NULL CONSTRAINT DF_agreement_history_occurred DEFAULT SYSUTCDATETIME(),
        CONSTRAINT FK_agreement_history_agreement FOREIGN KEY(agreement_id)
            REFERENCES pt.pricing_agreement(agreement_id)
    );

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;