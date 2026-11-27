import pytest
from src.quality.validation import normalize, InvalidRecord, validate_relations

BASE = {
    "id": 1,
    "order_id": 1,
    "product_id": 1,
    "quantity": 2,
    "unit_price": "12.40",
    "discount": "1.00",
    "updated_at": "2025-01-02T00:00:00Z",
}


@pytest.mark.parametrize(
    "field,value",
    [
        ("id", None),
        ("quantity", -1),
        ("quantity", 1.5),
        ("unit_price", -3),
        ("unit_price", "NaN"),
        ("discount", 99),
        ("updated_at", "2025-02-30"),
        ("updated_at", "2025-01-01"),
    ],
)
def test_invalid(field, value):
    with pytest.raises(InvalidRecord):
        normalize("order_items", dict(BASE, **{field: value}))


def test_normalization():
    row = normalize(
        "order_items",
        dict(
            BASE,
            quantity="2",
            unit_price="12.4",
            updated_at="2025-01-01T21:00:00-03:00",
        ),
    )
    assert row["quantity"] == 2 and row["unit_price"] == "12.40"
    assert row["updated_at"] == "2025-01-02T00:00:00+00:00"


def test_reference_rejection():
    with pytest.raises(InvalidRecord, match="referência inexistente"):
        validate_relations(
            "order_items",
            normalize("order_items", BASE),
            {"orders": {}, "products": {}},
        )
