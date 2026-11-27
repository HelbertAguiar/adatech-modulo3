CREATE SCHEMA metadata;
CREATE SCHEMA raw;
CREATE SCHEMA curated;
CREATE SCHEMA dw;
CREATE SCHEMA mart_sales;
CREATE SCHEMA mart_inventory;
CREATE TABLE metadata.batches (
 batch_id uuid PRIMARY KEY, mode text NOT NULL CHECK(mode IN ('full','incremental','fixture')),
 source text NOT NULL, status text NOT NULL CHECK(status IN ('running','extracted','success','failed')),
 started_at timestamptz NOT NULL DEFAULT clock_timestamp(), finished_at timestamptz,
 lower_bound timestamptz, upper_bound timestamptz,
 extracted_count integer NOT NULL DEFAULT 0, accepted_count integer NOT NULL DEFAULT 0,
 rejected_count integer NOT NULL DEFAULT 0, duplicate_count integer NOT NULL DEFAULT 0,
 duration_seconds numeric, error text, attempts integer NOT NULL DEFAULT 1
);
CREATE TABLE metadata.checkpoints (
 source text PRIMARY KEY, watermark timestamptz NOT NULL, batch_id uuid NOT NULL REFERENCES metadata.batches
);
CREATE TABLE metadata.stage_metrics (
 batch_id uuid REFERENCES metadata.batches, stage text NOT NULL,
 rows_count integer NOT NULL, elapsed_seconds numeric NOT NULL,
 PRIMARY KEY(batch_id, stage)
);
