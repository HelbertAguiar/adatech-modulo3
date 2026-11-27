SET LOCAL TIME ZONE 'UTC';
INSERT INTO dw.dim_customer(customer_id,name,city,state)
SELECT id,name,city,state FROM curated.customers
ON CONFLICT(customer_id) DO UPDATE SET name=excluded.name,city=excluded.city,state=excluded.state;
INSERT INTO dw.dim_category(category_id,name) SELECT id,name FROM curated.categories
ON CONFLICT(category_id) DO UPDATE SET name=excluded.name;
INSERT INTO dw.dim_payment_method(method) VALUES ('pix'),('credit_card'),('boleto'),('mixed'),('unconfirmed')
ON CONFLICT(method) DO NOTHING;

-- Remove versões consecutivas sem mudança de atributo de negócio.
CREATE TEMP TABLE product_history ON COMMIT DROP AS
WITH attrs AS (
 SELECT v.*, payload - 'updated_at' AS attributes,
 lag(payload - 'updated_at') OVER (PARTITION BY product_id ORDER BY valid_from) AS previous
 FROM curated.product_versions v
), changed AS (
 SELECT * FROM attrs WHERE previous IS DISTINCT FROM attributes
)
SELECT *, lead(valid_from,1,'infinity'::timestamptz) OVER(PARTITION BY product_id ORDER BY valid_from) AS valid_to
FROM changed;
UPDATE dw.dim_product SET is_current=false WHERE is_current;
INSERT INTO dw.dim_product(product_id,name,category_id,category_name,price,min_stock,valid_from,valid_to,is_current)
SELECT h.product_id, h.payload->>'name', (h.payload->>'category_id')::bigint,c.name,
 (h.payload->>'price')::numeric,(h.payload->>'min_stock')::integer,h.valid_from,h.valid_to,h.valid_to='infinity'
FROM product_history h JOIN curated.categories c ON c.id=(h.payload->>'category_id')::bigint
ON CONFLICT(product_id,valid_from) DO UPDATE SET valid_to=excluded.valid_to,is_current=excluded.is_current,
 name=excluded.name,category_name=excluded.category_name,price=excluded.price,min_stock=excluded.min_stock;

INSERT INTO dw.dim_date(date_key,full_date,year,month,day,quarter)
SELECT to_char(d,'YYYYMMDD')::integer,d::date,extract(year FROM d),extract(month FROM d),extract(day FROM d),extract(quarter FROM d)
FROM generate_series(
 (SELECT min(created_at)::date FROM curated.products)::timestamp,
 (SELECT max(day)::date FROM (
 SELECT reference_at AS day FROM curated.stock UNION ALL SELECT ordered_at FROM curated.orders
 UNION ALL SELECT occurred_at FROM curated.inventory_movements) dates)::timestamp, interval '1 day') d
ON CONFLICT(date_key) DO NOTHING;

DELETE FROM dw.fact_sales;
DELETE FROM dw.fact_inventory_movement;
DELETE FROM dw.fact_inventory_snapshot;
-- Total confirmado por pedido, nunca join de cada item a cada pagamento.
WITH paid AS (
 SELECT order_id,sum(amount) FILTER(WHERE status='confirmed') AS amount,
 CASE WHEN count(DISTINCT method) FILTER(WHERE status='confirmed')>1 THEN 'mixed'
 ELSE max(method) FILTER(WHERE status='confirmed') END AS method
 FROM curated.payments GROUP BY 1
), totals AS (
 SELECT order_id,sum(quantity*unit_price-discount) AS amount FROM curated.order_items GROUP BY 1
)
INSERT INTO dw.fact_sales
SELECT i.id,o.id,to_char(o.ordered_at,'YYYYMMDD')::integer,c.customer_key,p.product_key,
 cat.category_key,m.payment_method_key,i.quantity,i.quantity*i.unit_price,i.discount,
 i.quantity*i.unit_price-i.discount,
 o.status='paid' AND coalesce(pay.amount,0)>=t.amount AND pay.method IS NOT NULL,
 o.ordered_at,i.raw_id
FROM curated.order_items i JOIN curated.orders o ON o.id=i.order_id
JOIN totals t ON t.order_id=o.id LEFT JOIN paid pay ON pay.order_id=o.id
JOIN dw.dim_customer c ON c.customer_id=o.customer_id
JOIN dw.dim_product p ON p.product_id=i.product_id AND o.ordered_at>=p.valid_from AND o.ordered_at<p.valid_to
JOIN dw.dim_category cat ON cat.category_id=p.category_id
JOIN dw.dim_payment_method m ON m.method=coalesce(pay.method,'unconfirmed');

INSERT INTO dw.fact_inventory_movement
SELECT i.id,to_char(i.occurred_at,'YYYYMMDD')::integer,p.product_key,c.category_key,i.order_item_id,
 i.kind,i.quantity,CASE WHEN i.kind='in' THEN i.quantity ELSE -i.quantity END,i.occurred_at,i.raw_id
FROM curated.inventory_movements i
JOIN dw.dim_product p ON p.product_id=i.product_id AND i.occurred_at>=p.valid_from AND i.occurred_at<p.valid_to
JOIN dw.dim_category c ON c.category_id=p.category_id;

-- Snapshot diário de fechamento, incluindo dias sem movimentos e saldo de abertura como entrada.
INSERT INTO dw.fact_inventory_snapshot
WITH daily AS (
 SELECT product_id,occurred_at::date AS day,sum(CASE WHEN kind='in' THEN quantity ELSE -quantity END) AS delta
 FROM curated.inventory_movements GROUP BY 1,2
), grid AS (
 SELECT p.id,d.date_key,d.full_date,coalesce(m.delta,0) AS delta
 FROM curated.products p JOIN curated.stock s ON s.id=p.id
 JOIN dw.dim_date d ON d.full_date BETWEEN p.created_at::date AND s.reference_at::date
 LEFT JOIN daily m ON m.product_id=p.id AND m.day=d.full_date
), balance AS (
 SELECT *,sum(delta) OVER(PARTITION BY id ORDER BY full_date) AS quantity FROM grid
)
SELECT b.id,b.date_key,p.product_key,c.category_key,b.quantity,p.min_stock
FROM balance b JOIN dw.dim_product p ON p.product_id=b.id
 AND (b.full_date+1)::timestamp AT TIME ZONE 'UTC' > p.valid_from
 AND (b.full_date+1)::timestamp AT TIME ZONE 'UTC' <= p.valid_to
JOIN dw.dim_category c ON c.category_id=p.category_id;

DO $$ BEGIN
 IF (SELECT count(*) FROM dw.fact_sales) <> (SELECT count(*) FROM curated.order_items) THEN
  RAISE EXCEPTION 'Itens sem versão dimensional válida';
 END IF;
 IF (SELECT count(*) FROM dw.fact_inventory_movement) <> (SELECT count(*) FROM curated.inventory_movements) THEN
  RAISE EXCEPTION 'Movimentos sem versão dimensional válida';
 END IF;
 IF EXISTS (
  SELECT 1 FROM curated.stock s LEFT JOIN (
   SELECT product_id,sum(CASE WHEN kind='in' THEN quantity ELSE -quantity END) AS quantity
   FROM curated.inventory_movements GROUP BY 1
  ) m ON m.product_id=s.id WHERE s.quantity<>coalesce(m.quantity,0)
 ) THEN RAISE EXCEPTION 'Estoque não reconcilia com movimentos'; END IF;
 IF EXISTS (
  SELECT 1 FROM curated.inventory_movements m JOIN curated.stock s ON m.product_id=s.id
  WHERE m.occurred_at>s.reference_at
 ) THEN RAISE EXCEPTION 'Movimento posterior à posição de estoque'; END IF;
END $$;
