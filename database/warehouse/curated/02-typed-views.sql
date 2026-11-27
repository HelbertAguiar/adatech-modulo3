-- Views tipadas sobre os registros normalizados; apenas o ETL escreve na base.
CREATE VIEW curated.categories AS SELECT (payload->>'id')::bigint AS id,
 (payload->>'name')::text AS name,
 (payload->>'updated_at')::timestamptz AS updated_at, raw_id FROM curated.records WHERE entity='categories';

CREATE VIEW curated.customers AS SELECT (payload->>'id')::bigint AS id,
 (payload->>'name')::text AS name,
 (payload->>'email')::text AS email,
 (payload->>'city')::text AS city,
 (payload->>'state')::text AS state,
 (payload->>'created_at')::timestamptz AS created_at,
 (payload->>'updated_at')::timestamptz AS updated_at, raw_id FROM curated.records WHERE entity='customers';

CREATE VIEW curated.products AS SELECT (payload->>'id')::bigint AS id,
 (payload->>'category_id')::bigint AS category_id,
 (payload->>'name')::text AS name,
 (payload->>'price')::numeric(14,2) AS price,
 (payload->>'min_stock')::integer AS min_stock,
 (payload->>'created_at')::timestamptz AS created_at,
 (payload->>'updated_at')::timestamptz AS updated_at, raw_id FROM curated.records WHERE entity='products';

CREATE VIEW curated.orders AS SELECT (payload->>'id')::bigint AS id,
 (payload->>'customer_id')::bigint AS customer_id,
 (payload->>'status')::text AS status,
 (payload->>'ordered_at')::timestamptz AS ordered_at,
 (payload->>'updated_at')::timestamptz AS updated_at, raw_id FROM curated.records WHERE entity='orders';

CREATE VIEW curated.order_items AS SELECT (payload->>'id')::bigint AS id,
 (payload->>'order_id')::bigint AS order_id,
 (payload->>'product_id')::bigint AS product_id,
 (payload->>'quantity')::integer AS quantity,
 (payload->>'unit_price')::numeric(14,2) AS unit_price,
 (payload->>'discount')::numeric(14,2) AS discount,
 (payload->>'updated_at')::timestamptz AS updated_at, raw_id FROM curated.records WHERE entity='order_items';

CREATE VIEW curated.payments AS SELECT (payload->>'id')::bigint AS id,
 (payload->>'order_id')::bigint AS order_id,
 (payload->>'method')::text AS method,
 (payload->>'status')::text AS status,
 (payload->>'amount')::numeric(14,2) AS amount,
 (payload->>'paid_at')::timestamptz AS paid_at,
 (payload->>'updated_at')::timestamptz AS updated_at, raw_id FROM curated.records WHERE entity='payments';

CREATE VIEW curated.stock AS SELECT (payload->>'id')::bigint AS id,
 (payload->>'quantity')::integer AS quantity,
 (payload->>'reference_at')::timestamptz AS reference_at,
 (payload->>'updated_at')::timestamptz AS updated_at, raw_id FROM curated.records WHERE entity='stock';

CREATE VIEW curated.inventory_movements AS SELECT (payload->>'id')::bigint AS id,
 (payload->>'product_id')::bigint AS product_id,
 (payload->>'order_item_id')::bigint AS order_item_id,
 (payload->>'kind')::text AS kind,
 (payload->>'quantity')::integer AS quantity,
 (payload->>'occurred_at')::timestamptz AS occurred_at,
 (payload->>'updated_at')::timestamptz AS updated_at, raw_id FROM curated.records WHERE entity='inventory_movements';

