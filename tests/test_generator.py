from collections import defaultdict
from decimal import Decimal
import pytest
from src.generators.synthetic import generate


def test_reproducible_and_integrity():
    args = dict(seed=7, customers=20, categories=4, products=12, orders=100)
    data = generate(**args)
    assert data == generate(**args)
    assert len(data["orders"]) == 100
    customers = {r["id"] for r in data["customers"]}
    products = {r["id"] for r in data["products"]}
    orders = {r["id"]: r for r in data["orders"]}
    items = {r["id"]: r for r in data["order_items"]}
    totals = defaultdict(Decimal)
    for item in items.values():
        assert item["product_id"] in products and item["order_id"] in orders
        totals[item["order_id"]] += (
            item["unit_price"] * item["quantity"] - item["discount"]
        )
    for order in orders.values():
        assert order["customer_id"] in customers
    for payment in data["payments"]:
        assert payment["amount"] == totals[payment["order_id"]]
        if payment["paid_at"]:
            assert payment["paid_at"] >= orders[payment["order_id"]]["ordered_at"]
    balances = defaultdict(int)
    sold = set()
    for movement in data["inventory_movements"]:
        balances[movement["product_id"]] += movement["quantity"] * (
            1 if movement["kind"] == "in" else -1
        )
        assert balances[movement["product_id"]] >= 0
        if movement["order_item_id"]:
            item = items[movement["order_item_id"]]
            assert orders[item["order_id"]]["status"] == "paid"
            assert movement["quantity"] == item["quantity"]
            sold.add(item["id"])
    assert sold == {
        i["id"] for i in items.values() if orders[i["order_id"]]["status"] == "paid"
    }
    assert all(balances[s["id"]] == s["quantity"] for s in data["stock"])
    assert len({r["ordered_at"].month for r in data["orders"]}) == 12


def test_invalid_size():
    with pytest.raises(ValueError):
        generate(products=0)
