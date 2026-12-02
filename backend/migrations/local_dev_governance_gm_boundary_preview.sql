-- PREVIEW ONLY — GM > 50% vs GM ≤ 50% at exactly 50% (middle opportunity-value band).
-- Inspect active pt.governance_band rows before applying boundary semantics in SQL.

SET NOCOUNT ON;

SELECT
    gb.band_id,
    gb.governance_version_id,
    gb.revenue_min,
    gb.revenue_max,
    gb.min_inclusive,
    gb.max_inclusive,
    gb.gm_min,
    gb.gm_max,
    gb.priority,
    CASE
        WHEN gb.gm_min IS NOT NULL AND gb.gm_max IS NULL THEN N'Expect GM > 50% route (exclusive lower bound at 0.5)'
        WHEN gb.gm_max IS NOT NULL AND gb.gm_min IS NULL THEN N'Expect GM ≤ 50% route (inclusive upper bound at 0.5)'
        ELSE N'Review manually'
    END AS recommended_interpretation
FROM pt.governance_band AS gb
JOIN pt.governance_version AS gv ON gv.governance_version_id = gb.governance_version_id
WHERE gv.effective_from <= SYSUTCDATETIME()
  AND (gv.effective_to IS NULL OR gv.effective_to > SYSUTCDATETIME())
  AND gv.version_number <> 9001
ORDER BY gb.priority, gb.band_id;