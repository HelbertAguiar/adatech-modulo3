-- Contrato tipado é validado em Python; JSONB permite auditar o registro normalizado completo.
CREATE TABLE curated.records (
 entity text NOT NULL, source_id bigint NOT NULL, payload jsonb NOT NULL,
 source_updated_at timestamptz NOT NULL, raw_id bigint NOT NULL REFERENCES raw.records,
 PRIMARY KEY(entity, source_id)
);
CREATE TABLE curated.product_versions (
 product_id bigint NOT NULL, valid_from timestamptz NOT NULL,
 payload jsonb NOT NULL, raw_id bigint NOT NULL REFERENCES raw.records,
 PRIMARY KEY(product_id, valid_from)
);
CREATE TABLE curated.quarantine (
 raw_id bigint PRIMARY KEY REFERENCES raw.records, batch_id uuid NOT NULL REFERENCES metadata.batches,
 entity text NOT NULL, payload jsonb NOT NULL, reason text NOT NULL,
 rejected_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
