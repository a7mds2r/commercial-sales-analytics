-- =============================================================================
-- 01_create_database.sql
-- Purpose : create the schemas and load the untouched raw CSV as text.
-- Grain   : raw.raw_superstore = one row per source line (the source Row ID).
-- Notes   : every column is loaded as VARCHAR so that no silent type coercion can
--           happen at ingest. Typing happens in 03_clean_data.sql, where it is
--           documented and validated.
-- Run from: the project root (paths are relative to it).
-- =============================================================================

CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS analytics;

DROP TABLE IF EXISTS raw.raw_superstore;

CREATE TABLE raw.raw_superstore AS
SELECT *
FROM read_csv(
    'data/raw/sample_superstore.csv',
    header       = true,
    encoding     = 'cp1252',   -- source file is Windows-1252, not UTF-8
    all_varchar  = true,
    sample_size  = -1          -- scan every row, no type guessing
);
