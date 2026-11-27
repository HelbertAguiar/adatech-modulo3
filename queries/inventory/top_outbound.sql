SELECT product_id,sum(outbound_units) AS outbound_units
FROM mart_inventory.movements GROUP BY 1 ORDER BY 2 DESC,1 LIMIT 10;
