CREATE TABLE dw.dim_date (
 date_key integer PRIMARY KEY, full_date date NOT NULL UNIQUE,
 year integer NOT NULL, month integer NOT NULL, day integer NOT NULL, quarter integer NOT NULL
);
CREATE TABLE dw.dim_customer (
 customer_key bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 customer_id bigint NOT NULL UNIQUE, name text NOT NULL, city text NOT NULL, state char(2) NOT NULL
);
CREATE TABLE dw.dim_category (
 category_key bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 category_id bigint NOT NULL UNIQUE, name text NOT NULL
);
CREATE TABLE dw.dim_product (
 product_key bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 product_id bigint NOT NULL, name text NOT NULL, category_id bigint NOT NULL,
 category_name text NOT NULL, price numeric(14,2) NOT NULL, min_stock integer NOT NULL,
 valid_from timestamptz NOT NULL, valid_to timestamptz NOT NULL DEFAULT 'infinity',
 is_current boolean NOT NULL, UNIQUE(product_id, valid_from), CHECK(valid_to > valid_from)
);
CREATE UNIQUE INDEX product_current ON dw.dim_product(product_id) WHERE is_current;
CREATE TABLE dw.dim_payment_method (
 payment_method_key bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, method text NOT NULL UNIQUE
);
CREATE TABLE dw.fact_sales (
 order_item_id bigint PRIMARY KEY, order_id bigint NOT NULL,
 date_key integer NOT NULL REFERENCES dw.dim_date,
 customer_key bigint NOT NULL REFERENCES dw.dim_customer,
 product_key bigint NOT NULL REFERENCES dw.dim_product,
 category_key bigint NOT NULL REFERENCES dw.dim_category,
 payment_method_key bigint NOT NULL REFERENCES dw.dim_payment_method,
 quantity integer NOT NULL CHECK(quantity > 0), gross_amount numeric(16,2) NOT NULL,
 discount_amount numeric(16,2) NOT NULL, net_amount numeric(16,2) NOT NULL,
 eligible boolean NOT NULL, ordered_at timestamptz NOT NULL,
 raw_id bigint NOT NULL REFERENCES raw.records,
 CHECK(net_amount = gross_amount - discount_amount)
);
CREATE TABLE dw.fact_inventory_movement (
 movement_id bigint PRIMARY KEY, date_key integer NOT NULL REFERENCES dw.dim_date,
 product_key bigint NOT NULL REFERENCES dw.dim_product,
 category_key bigint NOT NULL REFERENCES dw.dim_category,
 order_item_id bigint, kind text NOT NULL, quantity integer NOT NULL CHECK(quantity > 0),
 signed_quantity integer NOT NULL, occurred_at timestamptz NOT NULL,
 raw_id bigint NOT NULL REFERENCES raw.records
);
CREATE TABLE dw.fact_inventory_snapshot (
 product_id bigint NOT NULL, date_key integer NOT NULL REFERENCES dw.dim_date,
 product_key bigint NOT NULL REFERENCES dw.dim_product,
 category_key bigint NOT NULL REFERENCES dw.dim_category,
 quantity integer NOT NULL CHECK(quantity >= 0), min_stock integer NOT NULL,
 PRIMARY KEY(product_id, date_key)
);
CREATE INDEX ON dw.fact_sales(date_key);
CREATE INDEX ON dw.fact_inventory_movement(date_key);
