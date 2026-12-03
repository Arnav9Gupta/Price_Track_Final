-- PREVIEW (read-only): notification persistence schema vs backend repository expectations.
SET NOCOUNT ON;

IF DB_NAME() <> N'PriceTrack_Dev'
BEGIN
    SELECT N'Wrong database' AS check_name, DB_NAME() AS value;
    RETURN;
END;

SELECT t.name AS table_name, c.column_id, c.name AS column_name, ty.name AS type_name, c.is_nullable
FROM sys.tables AS t
INNER JOIN sys.schemas AS s ON s.schema_id = t.schema_id
INNER JOIN sys.columns AS c ON c.object_id = t.object_id
INNER JOIN sys.types AS ty ON c.user_type_id = ty.user_type_id
WHERE s.name = N'pt'
  AND t.name IN (N'notification_event', N'notification_recipient', N'notification_attempt')
ORDER BY t.name, c.column_id;

DECLARE @countSql nvarchar(max) = N'
    SELECT N''notification row counts'' AS check_name,
           (SELECT COUNT(*) FROM pt.notification_event) AS notification_event,
           (SELECT COUNT(*) FROM pt.notification_recipient) AS notification_recipient,
           (SELECT COUNT(*) FROM pt.notification_attempt) AS notification_attempt;';

IF OBJECT_ID(N'pt.notification_event', N'U') IS NOT NULL
    EXEC sys.sp_executesql @countSql;
ELSE
    SELECT N'notification row counts' AS check_name,
           CAST(NULL AS bigint) AS notification_event,
           CAST(NULL AS bigint) AS notification_recipient,
           CAST(NULL AS bigint) AS notification_attempt;

SELECT N'Migration C required' AS check_name,
       CASE
           WHEN OBJECT_ID(N'pt.notification_recipient', N'U') IS NULL
                OR OBJECT_ID(N'pt.notification_event', N'U') IS NULL
           THEN N'yes — tables missing (unexpected on PriceTrack_Dev)'
           ELSE N'no — reuse existing tables; backend uses dynamic insert'
       END AS status;