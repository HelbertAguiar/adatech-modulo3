"""Geração determinística: valores monetários decimais e estoque reconciliável."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
import random
from faker import Faker
from sqlalchemy import MetaData, Table, insert, text
from src.config.contracts import ENTITIES


def generate(
    seed=42,
    customers=1000,
    categories=10,
    products=500,
    orders=10000,
    start="2025-01-01",
):
    if min(customers, categories, products) < 1 or orders < 0:
        raise ValueError(
            "Clientes, categorias e produtos devem ser positivos; pedidos não negativos"
        )
    rng = random.Random(seed)
    fake = Faker("pt_BR")
    fake.seed_instance(seed)
    begin = datetime.fromisoformat(start).replace(tzinfo=timezone.utc)
    end = (
        begin.replace(year=begin.year + 1)
        if not (begin.month == 2 and begin.day == 29)
        else begin.replace(year=begin.year + 1, day=28)
    )
    result = {name: [] for name in ENTITIES}
    result["categories"] = [
        dict(id=i, name=f"Categoria {i:02}", updated_at=begin)
        for i in range(1, categories + 1)
    ]
    result["customers"] = [
        dict(
            id=i,
            name=fake.name(),
            email=f"cliente{i}@example.test",
            city=fake.city(),
            state=fake.estado_sigla(),
            created_at=begin,
            updated_at=begin,
        )
        for i in range(1, customers + 1)
    ]
    result["products"] = [
        dict(
            id=i,
            category_id=(i - 1) % categories + 1,
            name=f"Produto {i:04}",
            price=Decimal(rng.randint(1990, 99990)) / 100,
            min_stock=rng.randint(5, 20),
            created_at=begin,
            updated_at=begin,
        )
        for i in range(1, products + 1)
    ]
    events = sorted(
        begin
        + timedelta(
            seconds=rng.randint(3600, int((end - begin).total_seconds()) - 3600)
        )
        for _ in range(orders)
    )
    for oid, at in enumerate(events, 1):
        status = rng.choices(["paid", "pending", "cancelled"], [85, 10, 5])[0]
        result["orders"].append(
            dict(
                id=oid,
                customer_id=rng.randint(1, customers),
                status=status,
                ordered_at=at,
                updated_at=at,
            )
        )
        total = Decimal("0")
        for pid in rng.sample(range(1, products + 1), rng.randint(1, min(5, products))):
            price = result["products"][pid - 1]["price"]
            quantity = rng.choices([1, 2, 3, 4], [65, 20, 10, 5])[0]
            discount = (
                price * quantity * Decimal(rng.choice(["0", "0", "0.05", "0.10"]))
            ).quantize(Decimal(".01"))
            item = dict(
                id=len(result["order_items"]) + 1,
                order_id=oid,
                product_id=pid,
                quantity=quantity,
                unit_price=price,
                discount=discount,
                updated_at=at,
            )
            result["order_items"].append(item)
            total += price * quantity - discount
            if status == "paid":
                result["inventory_movements"].append(
                    dict(
                        id=0,
                        product_id=pid,
                        order_item_id=item["id"],
                        kind="out",
                        quantity=quantity,
                        occurred_at=at + timedelta(minutes=10),
                        updated_at=at + timedelta(minutes=10),
                    )
                )
        method = rng.choice(["pix", "credit_card", "boleto"])
        # Tentativas falhas adicionais provam que o join com pagamentos não multiplica itens.
        if rng.random() < 0.2:
            result["payments"].append(
                dict(
                    id=len(result["payments"]) + 1,
                    order_id=oid,
                    method=method,
                    status="failed",
                    amount=total,
                    paid_at=None,
                    updated_at=at,
                )
            )
        result["payments"].append(
            dict(
                id=len(result["payments"]) + 1,
                order_id=oid,
                method=method,
                status="confirmed" if status == "paid" else "pending",
                amount=total,
                paid_at=at + timedelta(minutes=2) if status == "paid" else None,
                updated_at=at + timedelta(minutes=2),
            )
        )
    outgoing = result["inventory_movements"]
    result["inventory_movements"] = []
    balances = {}
    for p in result["products"]:
        balances[p["id"]] = rng.randint(5, 30)
        result["inventory_movements"].append(
            dict(
                id=0,
                product_id=p["id"],
                order_item_id=None,
                kind="in",
                quantity=balances[p["id"]],
                occurred_at=begin,
                updated_at=begin,
            )
        )
    for movement in sorted(outgoing, key=lambda x: x["occurred_at"]):
        pid = movement["product_id"]
        if balances[pid] < movement["quantity"]:
            quantity = rng.randint(10, 40)
            result["inventory_movements"].append(
                dict(
                    id=0,
                    product_id=pid,
                    order_item_id=None,
                    kind="in",
                    quantity=quantity,
                    occurred_at=movement["occurred_at"] - timedelta(seconds=1),
                    updated_at=movement["occurred_at"] - timedelta(seconds=1),
                )
            )
            balances[pid] += quantity
        balances[pid] -= movement["quantity"]
        result["inventory_movements"].append(movement)
    result["inventory_movements"].sort(key=lambda x: x["occurred_at"])
    for i, movement in enumerate(result["inventory_movements"], 1):
        movement["id"] = i
    result["stock"] = [
        dict(
            id=pid,
            quantity=qty,
            reference_at=end - timedelta(seconds=1),
            updated_at=end - timedelta(seconds=1),
        )
        for pid, qty in balances.items()
    ]
    return result


def load(engine, data):
    with engine.begin() as conn:
        if conn.execute(text("SELECT EXISTS (SELECT 1 FROM products)")).scalar():
            raise ValueError(
                "Origem já contém dados; use um ambiente vazio para gerar a carga inicial"
            )
        meta = MetaData()
        for name, rows in data.items():
            table = Table(name, meta, autoload_with=conn)
            for offset in range(0, len(rows), 2000):
                conn.execute(insert(table), rows[offset : offset + 2000])
    return {name: len(rows) for name, rows in data.items()}
