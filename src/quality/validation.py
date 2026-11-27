"""Normalização estrita: não inventa chaves, datas nem valores financeiros ausentes."""

from datetime import timezone
from decimal import Decimal, InvalidOperation
import pandas as pd
from src.config.contracts import ENTITIES, NULLABLE, REFERENCES


class InvalidRecord(ValueError):
    pass


def normalize(entity, payload):
    if entity not in ENTITIES:
        raise InvalidRecord("entidade desconhecida")
    row = {}
    for field, kind in ENTITIES[entity].items():
        value = payload.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            if (entity, field) in NULLABLE:
                row[field] = None
                continue
            raise InvalidRecord(f"{field}: valor obrigatório ausente")
        try:
            if kind in ("bigint", "integer"):
                number = Decimal(str(value))
                if not number.is_finite() or number != number.to_integral_value():
                    raise ValueError("inteiro exigido")
                value = int(number)
                limit = 2**63 if kind == "bigint" else 2**31
                if not -limit <= value < limit:
                    raise ValueError("fora do intervalo")
            elif kind.startswith("numeric"):
                value = Decimal(str(value))
                if (
                    not value.is_finite()
                    or value < 0
                    or value >= Decimal("1000000000000")
                ):
                    raise ValueError("valor monetário inválido")
                value = str(value.quantize(Decimal(".01")))
            elif kind == "timestamptz":
                stamp = pd.Timestamp(value)
                if pd.isna(stamp) or stamp.tzinfo is None:
                    raise ValueError("data deve incluir fuso horário")
                value = stamp.to_pydatetime().astimezone(timezone.utc).isoformat()
            else:
                if not isinstance(value, str):
                    raise ValueError("texto exigido")
                value = value.strip()
            row[field] = value
        except (ValueError, TypeError, OverflowError, InvalidOperation) as exc:
            raise InvalidRecord(f"{field}: formato ou valor inválido") from exc
    for field in (
        "id",
        "category_id",
        "customer_id",
        "product_id",
        "order_id",
        "order_item_id",
    ):
        if field in row and row[field] is not None and row[field] <= 0:
            raise InvalidRecord(f"{field}: chave deve ser positiva")
    for field in ("quantity", "min_stock"):
        if field in row and row[field] < (
            1 if entity in ("order_items", "inventory_movements") else 0
        ):
            raise InvalidRecord(f"{field}: quantidade inválida")
    choices = {
        "orders": {"status": {"paid", "pending", "cancelled"}},
        "payments": {
            "status": {"confirmed", "pending", "failed"},
            "method": {"pix", "credit_card", "boleto"},
        },
        "inventory_movements": {"kind": {"in", "out"}},
    }
    for field, allowed in choices.get(entity, {}).items():
        row[field] = row[field].lower()
        if row[field] not in allowed:
            raise InvalidRecord(f"{field}: domínio inválido")
    if entity == "customers":
        row["email"] = row["email"].lower()
        row["state"] = row["state"].upper()
        if "@" not in row["email"] or len(row["state"]) != 2:
            raise InvalidRecord("email ou UF inválido")
    if (
        entity == "order_items"
        and Decimal(row["discount"]) > Decimal(row["unit_price"]) * row["quantity"]
    ):
        raise InvalidRecord("desconto superior ao valor bruto")
    if entity == "payments" and row["status"] == "confirmed" and row["paid_at"] is None:
        raise InvalidRecord("pagamento confirmado sem data")
    for field in ("created_at", "ordered_at", "paid_at", "reference_at", "occurred_at"):
        if row.get(field) and row[field] > row["updated_at"]:
            raise InvalidRecord(f"{field}: posterior à atualização")
    return row


def validate_relations(entity, row, state):
    for field, target in REFERENCES.get(entity, {}).items():
        key = row[field]
        if key is not None and key not in state[target]:
            raise InvalidRecord(f"{field}: referência inexistente em {target}")
    if entity == "orders":
        if row["ordered_at"] < state["customers"][row["customer_id"]]["created_at"]:
            raise InvalidRecord("pedido anterior ao cadastro do cliente")
    if entity == "order_items":
        order = state["orders"][row["order_id"]]
        product = state["products"][row["product_id"]]
        if order["ordered_at"] < product["created_at"]:
            raise InvalidRecord("item anterior ao cadastro do produto")
    if entity == "payments" and row["paid_at"]:
        if row["paid_at"] < state["orders"][row["order_id"]]["ordered_at"]:
            raise InvalidRecord("pagamento anterior ao pedido")
    if entity == "inventory_movements":
        if row["occurred_at"] < state["products"][row["product_id"]]["created_at"]:
            raise InvalidRecord("movimento anterior ao produto")
        if row["order_item_id"]:
            item = state["order_items"][row["order_item_id"]]
            order = state["orders"][item["order_id"]]
            if (
                row["kind"] != "out"
                or row["product_id"] != item["product_id"]
                or row["quantity"] != item["quantity"]
            ):
                raise InvalidRecord("movimentação incompatível com item vendido")
            if order["status"] != "paid" or row["occurred_at"] < order["ordered_at"]:
                raise InvalidRecord("saída sem pedido pago ou anterior ao pedido")
