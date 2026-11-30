/*
  local_dev_opportunity_join_diagnostics.sql
  READ-ONLY diagnostics for PriceTrack_Dev (and cross-database notes).
  Run in SSMS on PriceTrack_Dev. Share all result sets before any data update script.

  Architecture note (from Step6C + backend config):
    pt.pricing_case lives in PriceTrack_Dev.
    FastAPI OpportunityReader reads dbo.salesforce_opportunities from PROJECT_TRACK_DATABASE
    (default: sandbox_project-track), NOT necessarily PriceTrack_Dev.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

/* 1 — Confirm pricing case inventory */
SELECT COUNT_BIG(*) AS pricing_case_count FROM pt.pricing_case;

SELECT
    pc.case_id,
    pc.opportunity_id AS pricing_case_opportunity_id,
    pc.proposal_number AS pricing_case_proposal_number,
    pc.case_status,
    pc.created_at
FROM pt.pricing_case AS pc
ORDER BY pc.created_at, pc.case_id;

/* 2 — Does salesforce_opportunities exist IN PriceTrack_Dev? */
SELECT
    CASE WHEN OBJECT_ID(N'dbo.salesforce_opportunities', N'U') IS NOT NULL THEN N'yes' ELSE N'no' END AS sf_table_in_price_track_dev;

IF OBJECT_ID(N'dbo.salesforce_opportunities', N'U') IS NOT NULL
BEGIN
    SELECT COUNT_BIG(*) AS sf_row_count_price_track_dev FROM dbo.salesforce_opportunities;
    SELECT COUNT_BIG(*) AS sf_distinct_opportunity_id_dev
    FROM (
        SELECT DISTINCT NULLIF(LTRIM(RTRIM(CONVERT(NVARCHAR(4000), [Opportunity ID]))), N'') AS oid
        FROM dbo.salesforce_opportunities
    ) AS x
    WHERE x.oid IS NOT NULL;
END
ELSE
BEGIN
    SELECT N'dbo.salesforce_opportunities is absent in PriceTrack_Dev — joins in this database will always fail.' AS message;
END;

/* 3 — Match pricing_case.opportunity_id to PriceTrack_Dev salesforce (if table exists) */
IF OBJECT_ID(N'dbo.salesforce_opportunities', N'U') IS NOT NULL
BEGIN
    ;WITH pc AS (
        SELECT
            pc.case_id,
            pc.opportunity_id,
            NULLIF(LTRIM(RTRIM(pc.opportunity_id)), N'') AS opp_trim,
            UPPER(NULLIF(LTRIM(RTRIM(pc.opportunity_id)), N'')) AS opp_upper
        FROM pt.pricing_case AS pc
    ),
    sf AS (
        SELECT
            NULLIF(LTRIM(RTRIM(CONVERT(NVARCHAR(4000), [Opportunity ID]))), N'') AS oid_trim,
            UPPER(NULLIF(LTRIM(RTRIM(CONVERT(NVARCHAR(4000), [Opportunity ID]))), N'') AS oid_upper,
            [Opportunity Name],
            [Proposal Number],
            [Stage Name]
        FROM dbo.salesforce_opportunities
    )
    SELECT
        pc.case_id,
        pc.opportunity_id,
        CASE WHEN sf.oid_trim IS NOT NULL THEN N'matched' ELSE N'unmatched' END AS join_status,
        CASE WHEN sf.oid_trim IS NOT NULL THEN sf.[Opportunity Name] ELSE NULL END AS sf_opportunity_name,
        CASE WHEN sf.oid_trim IS NOT NULL THEN sf.[Proposal Number] ELSE NULL END AS sf_proposal_number,
        CASE WHEN sf.oid_trim IS NOT NULL THEN sf.[Stage Name] ELSE NULL END AS sf_stage_name
    FROM pc
    LEFT JOIN sf ON sf.oid_trim = pc.opp_trim
    ORDER BY pc.opportunity_id;

    SELECT
        COUNT(*) AS unmatched_case_rows
    FROM pt.pricing_case AS pc
    LEFT JOIN dbo.salesforce_opportunities AS o
        ON NULLIF(LTRIM(RTRIM(CONVERT(NVARCHAR(4000), o.[Opportunity ID]))), N'')
           = NULLIF(LTRIM(RTRIM(pc.opportunity_id)), N'')
    WHERE o.[Opportunity ID] IS NULL;

    /* Uppercase-normalized retry (detect case mismatch) */
    SELECT
        COUNT(*) AS unmatched_after_uppercase
    FROM pt.pricing_case AS pc
    LEFT JOIN dbo.salesforce_opportunities AS o
        ON UPPER(NULLIF(LTRIM(RTRIM(CONVERT(NVARCHAR(4000), o.[Opportunity ID]))), N''))
           = UPPER(NULLIF(LTRIM(RTRIM(pc.opportunity_id)), N''))
    WHERE o.[Opportunity ID] IS NULL;
END;

/* 4 — Duplicate opportunity IDs in pricing_case */
SELECT opportunity_id, COUNT(*) AS row_count
FROM pt.pricing_case
GROUP BY opportunity_id
HAVING COUNT(*) > 1;

/* 5 — Opportunity IDs in pricing_case NOT found by exact match (in Dev SF table if present) */
IF OBJECT_ID(N'dbo.salesforce_opportunities', N'U') IS NOT NULL
BEGIN
    SELECT pc.opportunity_id
    FROM pt.pricing_case AS pc
    WHERE NOT EXISTS (
        SELECT 1
        FROM dbo.salesforce_opportunities AS o
        WHERE NULLIF(LTRIM(RTRIM(CONVERT(NVARCHAR(4000), o.[Opportunity ID]))), N'')
              = NULLIF(LTRIM(RTRIM(pc.opportunity_id)), N'')
    )
    ORDER BY pc.opportunity_id;

    /* Sample keys from salesforce in Dev (pattern sanity) */
    SELECT TOP (20)
        NULLIF(LTRIM(RTRIM(CONVERT(NVARCHAR(4000), [Opportunity ID]))), N'') AS opportunity_id,
        [Opportunity Name],
        [Proposal Number],
        [Stage Name]
    FROM dbo.salesforce_opportunities
  ORDER BY [Opportunity ID];
END;

/* 6 — Proposal-number join alternate (logical FK) */
IF OBJECT_ID(N'dbo.salesforce_opportunities', N'U') IS NOT NULL
BEGIN
    SELECT
        pc.case_id,
        pc.proposal_number AS pc_proposal,
        pc.opportunity_id AS pc_opp_id,
        o.[Proposal Number] AS sf_proposal,
        o.[Opportunity ID] AS sf_opp_id,
        CASE
            WHEN NULLIF(LTRIM(RTRIM(pc.proposal_number)), N'') IS NOT NULL
                 AND NULLIF(LTRIM(RTRIM(CONVERT(NVARCHAR(4000), o.[Proposal Number]))), N'')
                     = NULLIF(LTRIM(RTRIM(pc.proposal_number)), N'')
            THEN N'proposal_match_id_mismatch'
            ELSE N'no_proposal_match'
        END AS proposal_join_hint
    FROM pt.pricing_case AS pc
    LEFT JOIN dbo.salesforce_opportunities AS o
        ON NULLIF(LTRIM(RTRIM(CONVERT(NVARCHAR(4000), o.[Proposal Number]))), N'')
           = NULLIF(LTRIM(RTRIM(pc.proposal_number)), N'')
    ORDER BY pc.created_at, pc.case_id;
END;

/* 7 — Column types for join keys */
SELECT
    c.TABLE_SCHEMA,
    c.TABLE_NAME,
    c.COLUMN_NAME,
    c.DATA_TYPE,
    c.CHARACTER_MAXIMUM_LENGTH
FROM INFORMATION_SCHEMA.COLUMNS AS c
WHERE (c.TABLE_SCHEMA = N'pt' AND c.TABLE_NAME = N'pricing_case' AND c.COLUMN_NAME IN (N'opportunity_id', N'proposal_number', N'case_id'))
   OR (c.TABLE_SCHEMA = N'dbo' AND c.TABLE_NAME = N'salesforce_opportunities' AND c.COLUMN_NAME IN (N'Opportunity ID', N'Proposal Number'))
ORDER BY c.TABLE_NAME, c.COLUMN_NAME;

/* 8 — case_display_id column (short Case ID) */
SELECT
    CASE WHEN COL_LENGTH(N'pt.pricing_case', N'case_display_id') IS NOT NULL THEN N'yes' ELSE N'no' END AS has_case_display_id;

/* 9 — Assignments (verified mapping sources) */
SELECT
    ca.case_id,
    ca.assignment_role,
    u.email,
    COALESCE(NULLIF(LTRIM(RTRIM(u.display_name)), N''), u.email) AS display_name
FROM pt.case_assignment AS ca
JOIN dbo.auth_users AS u ON u.id = ca.user_id
WHERE ca.case_id IN (SELECT case_id FROM pt.pricing_case)
ORDER BY ca.case_id, ca.assignment_role;

SELECT DISTINCT assignment_role
FROM pt.case_assignment
WHERE case_id IN (SELECT case_id FROM pt.pricing_case)
ORDER BY assignment_role;

/* 10 — Working draft vertical / BU surrogate */
SELECT pc.case_id, wd.vertical, wd.currency_code
FROM pt.pricing_case AS pc
LEFT JOIN pt.working_draft AS wd ON wd.case_id = pc.case_id
ORDER BY pc.created_at, pc.case_id;

/* 11 — Manual follow-up: run the same opportunity-ID match in PROJECT_TRACK_DATABASE
         (e.g. sandbox_project-track) if section 2 shows zero SF rows or all unmatched in Dev. */
SELECT N'Next step' AS instruction,
       N'In SSMS, connect query window to PROJECT_TRACK_DATABASE (see backend .env PROJECT_TRACK_DATABASE) and run:
SELECT COUNT_BIG(*) FROM dbo.salesforce_opportunities;
SELECT TOP (5) [Opportunity ID],[Opportunity Name],[Proposal Number] FROM dbo.salesforce_opportunities
WHERE [Opportunity ID] IN (SELECT opportunity_id FROM PriceTrack_Dev.pt.pricing_case);' AS run_in_project_track_db;