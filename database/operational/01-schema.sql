CREATE TABLE categories (
 id bigint PRIMARY KEY, name text NOT NULL UNIQUE,
 updated_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TABLE customers (
 id bigint PRIMARY KEY, name text NOT NULL, email text NOT NULL UNIQUE,
 city text NOT NULL, state char(2) NOT NULL,
 created_at timestamptz NOT NULL, updated_at timestamptz NOT NULL
);
CREATE TABLE products (
 id bigint PRIMARY KEY, category_id bigint NOT NULL REFERENCES categories,
 name text NOT NULL, price numeric(14,2) NOT NULL CHECK(price >= 0),
 min_stock integer NOT NULL CHECK(min_stock >= 0),
 created_at timestamptz NOT NULL, updated_at timestamptz NOT NULL,
 CHECK(updated_at >= created_at)
);
CREATE TABLE orders (
 id bigint PRIMARY KEY, customer_id bigint NOT NULL REFERENCES customers,
 status text NOT NULL CHECK(status IN ('paid','pending','cancelled')),
 ordered_at timestamptz NOT NULL, updated_at timestamptz NOT NULL
);
CREATE TABLE order_items (
 id bigint PRIMARY KEY, order_id bigint NOT NULL REFERENCES orders,
 product_id bigint NOT NULL REFERENCES products,
 quantity integer NOT NULL CHECK(quantity > 0),
 unit_price numeric(14,2) NOT NULL CHECK(unit_price >= 0),
 discount numeric(14,2) NOT NULL CHECK(discount >= 0 AND discount <= quantity * unit_price),
 updated_at timestamptz NOT NULL, UNIQUE(order_id, product_id)
);
CREATE TABLE payments (
 id bigint PRIMARY KEY, order_id bigint NOT NULL REFERENCES orders,
 method text NOT NULL CHECK(method IN ('pix','credit_card','boleto')),
 status text NOT NULL CHECK(status IN ('confirmed','pending','failed')),
 amount numeric(14,2) NOT NULL CHECK(amount >= 0),
 paid_at timestamptz, updated_at timestamptz NOT NULL,
 CHECK(status <> 'confirmed' OR paid_at IS NOT NULL)
);
CREATE TABLE stock (
 id bigint PRIMARY KEY REFERENCES products(id),
 quantity integer NOT NULL CHECK(quantity >= 0),
 reference_at timestamptz NOT NULL, updated_at timestamptz NOT NULL
);
CREATE TABLE inventory_movements (
 id bigint PRIMARY KEY, product_id bigint NOT NULL REFERENCES products,
 order_item_id bigint REFERENCES order_items,
 kind text NOT NULL CHECK(kind IN ('in','out')),
 quantity integer NOT NULL CHECK(quantity > 0),
 occurred_at timestamptz NOT NULL, updated_at timestamptz NOT NULL,
 CHECK(order_item_id IS NULL OR kind = 'out')
);
CREATE UNIQUE INDEX one_sale_movement ON inventory_movements(order_item_id) WHERE order_item_id IS NOT NULL;
CREATE INDEX ON orders(customer_id);
CREATE INDEX ON order_items(product_id);
CREATE INDEX ON payments(order_id);
CREATE INDEX ON inventory_movements(product_id, occurred_at);
CREATE FUNCTION stamp_update() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN NEW.updated_at = clock_timestamp(); RETURN NEW; END $$;
DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['categories','customers','products','orders','order_items','payments','stock','inventory_movements'] LOOP
  EXECUTE format('CREATE INDEX ON %I(updated_at)', t);
  EXECUTE format('CREATE TRIGGER stamp_update BEFORE UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION stamp_update()', t);
 END LOOP;
END $$;
