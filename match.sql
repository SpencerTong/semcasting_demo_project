-- =============================================================================
-- Step 6 — THE MATCHBACK QUERY  (run this in Snowsight for the demo payoff)
-- =============================================================================
-- Deterministically joins ad exposures to known customers on the hashed email,
-- then reports: how many exposures matched, the match rate, and how many of the
-- matched people actually converted (attributed conversions).
--
-- The join key is EMAIL_HASH -- a one-way SHA-256 fingerprint. We never compare
-- raw email addresses, yet matching is exact because the same email always
-- hashes to the same value.

USE WAREHOUSE DEMO_WH;
USE DATABASE MATCHBACK;
USE SCHEMA PUBLIC;

-- The CRM hashes deduplicated, so the LEFT JOIN can't fan out and overcount.
SELECT
    COUNT(*)                                            AS total_exposures,
    COUNT(c.email_hash)                                 AS matched_exposures,
    ROUND(100.0 * COUNT(c.email_hash) / COUNT(*), 1)    AS match_rate_pct,
    COUNT(CASE WHEN c.email_hash IS NOT NULL AND e.converted
               THEN 1 END)                              AS attributed_conversions
FROM AD_EXPOSURES e
LEFT JOIN (SELECT DISTINCT email_hash FROM CRM_RECORDS) c
    ON e.email_hash = c.email_hash;


