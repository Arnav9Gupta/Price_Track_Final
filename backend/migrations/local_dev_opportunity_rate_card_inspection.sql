/*
  local_dev_opportunity_rate_card_inspection.sql
  READ-ONLY — execute in SSMS with database context PriceTrack_Dev.

  Salesforce source (verified backend default):
    [sandbox_project-track].dbo.salesforce_opportunities
  FastAPI join key (OpportunityReader):
    UPPER(LTRIM(RTRIM(CONVERT(nvarchar(4000), [Opportunity ID]))))
    = UPPER(LTRIM(RTRIM(pricing_case.opportunity_id)))

  Maps [Opportunity Type] → three Live Rate Card Type labels (same rules as liveRateCardType.ts).
  Does not read or write Salesforce data in PriceTrack_Dev.
*/
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS warning, DB_NAME() AS current_database;
    RETURN;
END;

IF OBJECT_ID(N'pt.pricing_case', N'U') IS NULL
BEGIN
    THROW 59701, N'Missing pt.pricing_case in PriceTrack_Dev', 1;
END;

DECLARE @ProjectTrackDb sysname = N'sandbox_project-track';
DECLARE @SfTable nvarchar(512) = QUOTENAME(@ProjectTrackDb) + N'.dbo.salesforce_opportunities';

PRINT N'=== Context ===';
SELECT
    DB_NAME() AS current_database,
    @ProjectTrackDb AS project_track_database,
    @SfTable AS salesforce_table;

IF OBJECT_ID(@SfTable, N'U') IS NULL
BEGIN
    SELECT
        N'SF table missing' AS status,
        @SfTable AS expected_object,
        N'Confirm login can read sandbox_project-track on this SQL Server instance (same server as PriceTrack_Dev).' AS action;
    RETURN;
END;

PRINT N'=== Row counts (expect 15 pricing cases; ~25 SF opportunities in Project Track) ===';
SELECT COUNT_BIG(*) AS pricing_case_count FROM pt.pricing_case;

DECLARE @sfCountSql nvarchar(max) = N'SELECT COUNT_BIG(*) AS salesforce_opportunity_count FROM ' + @SfTable + N';';
EXEC sp_executesql @sfCountSql;

PRINT N'=== Local mirror check (should be absent — SF is not in PriceTrack_Dev) ===';
SELECT
    CASE
        WHEN OBJECT_ID(N'dbo.salesforce_opportunities', N'U') IS NULL THEN N'absent (expected)'
        ELSE N'present — do not use for Live mapping; use ' + @SfTable
    END AS salesforce_opportunities_in_price_track_dev;

PRINT N'=== All pricing cases + Salesforce type + mapped Rate Card Type ===';
DECLARE @mainSql nvarchar(max) = N'
;WITH pricing AS (
    SELECT
        pc.case_id,
        pc.opportunity_id,
        pc.proposal_number,
        pc.case_status,
        pc.created_at,
        UPPER(NULLIF(LTRIM(RTRIM(CONVERT(NVARCHAR(4000), pc.opportunity_id))), N'''')) AS opp_id_norm
    FROM pt.pricing_case AS pc
),
sf AS (
    SELECT
        UPPER(NULLIF(LTRIM(RTRIM(CONVERT(NVARCHAR(4000), [Opportunity ID]))), N'''')) AS opp_id_norm,
        CONVERT(NVARCHAR(4000), [Opportunity ID]) AS salesforce_opportunity_id,
        [Opportunity Name] AS opportunity_name,
        [Proposal Number] AS salesforce_proposal_number,
        [Opportunity Type] AS salesforce_opportunity_type
    FROM ' + @SfTable + N'
)
SELECT
    p.case_id,
    p.opportunity_id AS pricing_case_opportunity_id,
    p.proposal_number AS pricing_case_proposal_number,
    p.case_status,
    sf.salesforce_opportunity_id,
    sf.opportunity_name,
    sf.salesforce_proposal_number,
    sf.salesforce_opportunity_type,
    CASE LOWER(LTRIM(RTRIM(sf.salesforce_opportunity_type)))
        WHEN N''expansion'' THEN N''New Business · Existing customer''
        WHEN N''existing expansion'' THEN N''New Business · Existing customer''
        WHEN N''new business'' THEN N''New Business · New customer''
        WHEN N''existing new business'' THEN N''New Business · New customer''
        WHEN N''renewal'' THEN N''Renewal''
        WHEN N''existing renewal'' THEN N''Renewal''
        WHEN N''new business · existing customer'' THEN N''New Business · Existing customer''
        WHEN N''new business · new customer'' THEN N''New Business · New customer''
        ELSE N''UNMAPPED''
    END AS mapped_rate_card_type,
    CASE
        WHEN sf.opp_id_norm IS NULL THEN N''MISSING_SF_ROW''
        WHEN NULLIF(LTRIM(RTRIM(sf.salesforce_opportunity_type)), N'''') IS NULL THEN N''MISSING_OPPORTUNITY_TYPE''
        WHEN LOWER(LTRIM(RTRIM(sf.salesforce_opportunity_type))) IN (
            N''expansion'', N''existing expansion'',
            N''new business'', N''existing new business'',
            N''renewal'', N''existing renewal'',
            N''new business · existing customer'', N''new business · new customer''
        ) THEN N''MAPPED''
        ELSE N''UNMAPPED_TYPE''
    END AS mapping_status
FROM pricing AS p
LEFT JOIN sf ON sf.opp_id_norm = p.opp_id_norm
ORDER BY p.created_at, p.case_id;
';
EXEC sp_executesql @mainSql;

PRINT N'=== Verify main grid row count (expect 15) ===';
SELECT COUNT_BIG(*) AS pricing_case_rows_in_main_grid FROM pt.pricing_case;

PRINT N'=== Duplicate [Opportunity ID] in Project Track (would break 1:1 joins) ===';
DECLARE @dupSql nvarchar(max) = N'
SELECT
    UPPER(NULLIF(LTRIM(RTRIM(CONVERT(NVARCHAR(4000), [Opportunity ID]))), N'''')) AS opp_id_norm,
    COUNT_BIG(*) AS sf_row_count
FROM ' + @SfTable + N'
WHERE NULLIF(LTRIM(RTRIM(CONVERT(NVARCHAR(4000), [Opportunity ID]))), N'''') IS NOT NULL
GROUP BY UPPER(NULLIF(LTRIM(RTRIM(CONVERT(NVARCHAR(4000), [Opportunity ID]))), N''''))
HAVING COUNT_BIG(*) > 1;
';
EXEC sp_executesql @dupSql;

PRINT N'=== Mapping status summary (all pricing cases) ===';
DECLARE @summarySql nvarchar(max) = N'
;WITH pricing AS (
    SELECT
        pc.case_id,
        UPPER(NULLIF(LTRIM(RTRIM(CONVERT(NVARCHAR(4000), pc.opportunity_id))), N'''')) AS opp_id_norm
    FROM pt.pricing_case AS pc
),
sf AS (
    SELECT
        UPPER(NULLIF(LTRIM(RTRIM(CONVERT(NVARCHAR(4000), [Opportunity ID]))), N'''')) AS opp_id_norm,
        [Opportunity Type] AS salesforce_opportunity_type
    FROM ' + @SfTable + N'
),
joined AS (
    SELECT
        p.case_id,
        sf.salesforce_opportunity_type,
        CASE
            WHEN sf.opp_id_norm IS NULL THEN N''MISSING_SF_ROW''
            WHEN NULLIF(LTRIM(RTRIM(sf.salesforce_opportunity_type)), N'''') IS NULL THEN N''MISSING_OPPORTUNITY_TYPE''
            WHEN LOWER(LTRIM(RTRIM(sf.salesforce_opportunity_type))) IN (
                N''expansion'', N''existing expansion'',
                N''new business'', N''existing new business'',
                N''renewal'', N''existing renewal'',
                N''new business · existing customer'', N''new business · new customer''
            ) THEN N''MAPPED''
            ELSE N''UNMAPPED_TYPE''
        END AS mapping_status
    FROM pricing AS p
    LEFT JOIN sf ON sf.opp_id_norm = p.opp_id_norm
)
SELECT mapping_status, COUNT_BIG(*) AS case_count
FROM joined
GROUP BY mapping_status
ORDER BY mapping_status;
';
EXEC sp_executesql @summarySql;

PRINT N'=== Unmapped or unmatched pricing cases (needs attention) ===';
DECLARE @unmappedSql nvarchar(max) = N'
;WITH pricing AS (
    SELECT
        pc.case_id,
        pc.opportunity_id,
        UPPER(NULLIF(LTRIM(RTRIM(CONVERT(NVARCHAR(4000), pc.opportunity_id))), N'''')) AS opp_id_norm
    FROM pt.pricing_case AS pc
),
sf AS (
    SELECT
        UPPER(NULLIF(LTRIM(RTRIM(CONVERT(NVARCHAR(4000), [Opportunity ID]))), N'''')) AS opp_id_norm,
        [Opportunity Type] AS salesforce_opportunity_type
    FROM ' + @SfTable + N'
)
SELECT
    p.case_id,
    p.opportunity_id,
    sf.salesforce_opportunity_type,
    CASE
        WHEN sf.opp_id_norm IS NULL THEN N''MISSING_SF_ROW''
        WHEN NULLIF(LTRIM(RTRIM(sf.salesforce_opportunity_type)), N'''') IS NULL THEN N''MISSING_OPPORTUNITY_TYPE''
        ELSE N''UNMAPPED_TYPE''
    END AS reason
FROM pricing AS p
LEFT JOIN sf ON sf.opp_id_norm = p.opp_id_norm
WHERE
    sf.opp_id_norm IS NULL
    OR NULLIF(LTRIM(RTRIM(sf.salesforce_opportunity_type)), N'''') IS NULL
    OR LOWER(LTRIM(RTRIM(sf.salesforce_opportunity_type))) NOT IN (
        N''expansion'', N''existing expansion'',
        N''new business'', N''existing new business'',
        N''renewal'', N''existing renewal'',
        N''new business · existing customer'', N''new business · new customer''
    )
ORDER BY p.case_id;
';
EXEC sp_executesql @unmappedSql;

PRINT N'=== Distinct [Opportunity Type] values for the 15 pricing cases (joined SF rows only) ===';
DECLARE @distSql nvarchar(max) = N'
;WITH pricing AS (
    SELECT
        UPPER(NULLIF(LTRIM(RTRIM(CONVERT(NVARCHAR(4000), opportunity_id))), N'''')) AS opp_id_norm
    FROM pt.pricing_case
),
sf AS (
    SELECT
        UPPER(NULLIF(LTRIM(RTRIM(CONVERT(NVARCHAR(4000), [Opportunity ID]))), N'''')) AS opp_id_norm,
        [Opportunity Type] AS salesforce_opportunity_type
    FROM ' + @SfTable + N'
)
SELECT
    sf.salesforce_opportunity_type,
    COUNT_BIG(*) AS case_count
FROM pricing AS p
INNER JOIN sf ON sf.opp_id_norm = p.opp_id_norm
GROUP BY sf.salesforce_opportunity_type
ORDER BY case_count DESC;
';
EXEC sp_executesql @distSql;