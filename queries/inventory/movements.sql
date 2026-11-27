SELECT movement_date, sum(inbound_units) AS inbound_units, sum(outbound_units) AS outbound_units
FROM mart_inventory.movements GROUP BY 1 ORDER BY 1;
