#!/usr/bin/env bash
set -euo pipefail
for layer in metadata raw curated dw mart_sales mart_inventory; do
  for sql in /schema/"$layer"/*.sql; do
    psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -f "$sql"
  done
done
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -v dw_db="$POSTGRES_DB" -v bi_user="$BI_USER" -v bi_password="$BI_PASSWORD" -v mb_password="$METABASE_DB_PASSWORD" <<'SQL'
CREATE ROLE :"bi_user" LOGIN PASSWORD :'bi_password';
GRANT CONNECT ON DATABASE :"dw_db" TO :"bi_user";
GRANT USAGE ON SCHEMA mart_sales, mart_inventory TO :"bi_user";
GRANT SELECT ON ALL TABLES IN SCHEMA mart_sales, mart_inventory TO :"bi_user";
CREATE ROLE metabase_app LOGIN PASSWORD :'mb_password';
CREATE DATABASE metabase OWNER metabase_app;
SQL
