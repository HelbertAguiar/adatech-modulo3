CREATE TABLE raw.records (
 raw_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 batch_id uuid NOT NULL REFERENCES metadata.batches, source text NOT NULL,
 entity text NOT NULL, ordinal integer NOT NULL, source_id text,
 extracted_at timestamptz NOT NULL, ingested_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 payload jsonb NOT NULL, UNIQUE(batch_id, entity, ordinal)
);
CREATE INDEX ON raw.records(entity, source_id);
