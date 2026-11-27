CREATE VIEW mart_inventory.history AS
SELECT s.product_id, p.name AS product_name, c.name AS category_name, d.full_date AS reference_date,
 s.quantity, s.min_stock
FROM dw.fact_inventory_snapshot s JOIN dw.dim_date d USING(date_key)
JOIN dw.dim_product p USING(product_key) JOIN dw.dim_category c USING(category_key);
CREATE VIEW mart_inventory.movements AS
SELECT p.product_id, d.full_date AS movement_date,
 sum(CASE WHEN kind='in' THEN quantity ELSE 0 END) AS inbound_units,
 sum(CASE WHEN kind='out' THEN quantity ELSE 0 END) AS outbound_units,
 sum(signed_quantity) AS net_units
FROM dw.fact_inventory_movement f JOIN dw.dim_product p USING(product_key)
JOIN dw.dim_date d USING(date_key) GROUP BY 1,2;
CREATE VIEW mart_inventory.current_stock AS
WITH latest AS (SELECT max(reference_date) AS reference_date FROM mart_inventory.history),
 averages AS (
 SELECT h.product_id, avg(h.quantity) AS average_stock_30d, count(*) AS observed_days
 FROM mart_inventory.history h CROSS JOIN latest l
 WHERE h.reference_date BETWEEN l.reference_date-29 AND l.reference_date GROUP BY 1
), demand AS (
 SELECT m.product_id, sum(m.outbound_units) AS outbound_30d
 FROM mart_inventory.movements m CROSS JOIN latest l
 WHERE m.movement_date BETWEEN l.reference_date-29 AND l.reference_date GROUP BY 1
)
SELECT h.*, h.quantity < h.min_stock AS is_critical, h.quantity=0 AS is_out_of_stock,
 coalesce(d.outbound_30d,0) AS outbound_30d, a.average_stock_30d, a.observed_days,
 coalesce(d.outbound_30d,0)/NULLIF(a.average_stock_30d,0) AS turnover_30d,
 h.quantity / NULLIF(coalesce(d.outbound_30d,0)::numeric/a.observed_days,0) AS coverage_days
FROM mart_inventory.history h CROSS JOIN latest l
JOIN averages a ON true
LEFT JOIN demand d ON d.product_id=a.product_id
WHERE h.reference_date=l.reference_date AND h.product_id=a.product_id;
