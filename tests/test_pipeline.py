import json
import uuid
from decimal import Decimal
import pytest
from sqlalchemy import text
from src.pipelines.run import run
from src.generators.incremental import demo_increment

pytestmark = pytest.mark.integration


def scalar(engine, sql, params=None):
    with engine.connect() as c:
        return c.execute(text(sql), params or {}).scalar_one()


def test_end_to_end_reconciliation_and_idempotency(databases):
    source, dw = databases
    batch = run(source, dw)
    expected = scalar(
        source,
        """SELECT sum(i.quantity*i.unit_price-i.discount) FROM order_items i
        JOIN orders o ON i.order_id=o.id WHERE o.status='paid'""",
    )
    assert expected == scalar(dw, "SELECT sum(net_revenue) FROM mart_sales.monthly")
    assert scalar(dw, "SELECT count(*) FROM dw.fact_sales") == scalar(
        source, "SELECT count(*) FROM order_items"
    )
    assert scalar(dw, "SELECT count(*) FROM mart_inventory.current_stock") == 8
    assert scalar(
        dw, "SELECT sum(quantity) FROM mart_inventory.current_stock"
    ) == scalar(source, "SELECT sum(quantity) FROM stock")
    assert scalar(dw, "SELECT sum(net_units) FROM mart_inventory.movements") == scalar(
        source, "SELECT sum(quantity) FROM stock"
    )
    assert scalar(dw, "SELECT sum(units) FROM mart_sales.by_category") == scalar(
        dw, "SELECT sum(quantity) FROM dw.fact_sales WHERE eligible"
    )
    assert (
        scalar(dw, "SELECT sum(net_revenue) FROM mart_sales.by_payment_method")
        == expected
    )
    assert scalar(
        dw, "SELECT sum(net_amount)/count(DISTINCT order_id) FROM mart_sales.sales"
    ) == scalar(
        dw,
        "SELECT sum(net_amount)/count(DISTINCT order_id) FROM dw.fact_sales WHERE eligible",
    )
    raw_count = scalar(dw, "SELECT count(*) FROM raw.records")
    fact_count = scalar(dw, "SELECT count(*) FROM dw.fact_sales")
    run(source, dw, batch_id=batch)
    assert scalar(dw, "SELECT count(*) FROM raw.records") == raw_count
    run(source, dw, mode="full")
    assert scalar(dw, "SELECT count(*) FROM dw.fact_sales") == fact_count
    assert scalar(dw, "SELECT count(*) FROM dw.dim_product") == 8
    assert scalar(
        dw,
        "SELECT bool_and(extracted_count=accepted_count+rejected_count+duplicate_count) FROM metadata.batches",
    )


def test_incremental_scd2_and_event_time(databases):
    source, dw = databases
    run(source, dw)
    old_key = scalar(dw, "SELECT product_key FROM dw.dim_product WHERE product_id=1")
    old_count = scalar(dw, "SELECT count(*) FROM dw.fact_sales")
    old_revenue = scalar(dw, "SELECT sum(net_amount) FROM dw.fact_sales WHERE eligible")
    demo = demo_increment(source)
    batch = run(source, dw, mode="incremental")
    assert scalar(dw, "SELECT count(*) FROM dw.fact_sales") == old_count + 1
    assert scalar(dw, "SELECT count(*) FROM dw.dim_product WHERE product_id=1") == 2
    new_key = scalar(
        dw, "SELECT product_key FROM dw.dim_product WHERE product_id=1 AND is_current"
    )
    assert new_key != old_key
    assert (
        scalar(
            dw,
            "SELECT product_key FROM dw.fact_sales WHERE order_id=:id",
            {"id": demo["order_id"]},
        )
        == new_key
    )
    assert (
        scalar(
            dw,
            "SELECT count(*) FROM dw.fact_sales WHERE order_id<>:id AND product_key=:key",
            {"id": demo["order_id"], "key": new_key},
        )
        == 0
    )
    assert scalar(
        dw, "SELECT sum(net_amount) FROM dw.fact_sales WHERE eligible"
    ) == old_revenue + scalar(source, "SELECT price FROM products WHERE id=1")
    assert (
        scalar(
            dw,
            "SELECT extracted_count FROM metadata.batches WHERE batch_id=:id",
            {"id": batch},
        )
        == 14
    )
    empty = run(source, dw, mode="incremental")
    assert (
        scalar(
            dw,
            "SELECT extracted_count FROM metadata.batches WHERE batch_id=:id",
            {"id": empty},
        )
        == 0
    )
    assert scalar(dw, "SELECT count(*) FROM dw.dim_product WHERE product_id=1") == 2


@pytest.mark.parametrize("stage", ["raw", "curated"])
def test_failure_atomicity_and_resume(databases, stage):
    source, dw = databases
    run(source, dw)
    demo_increment(source)
    watermark = scalar(dw, "SELECT watermark FROM metadata.checkpoints")
    before = scalar(dw, "SELECT count(*) FROM dw.fact_sales")
    batch = str(uuid.uuid4())
    with pytest.raises(RuntimeError, match="Falha de teste"):
        run(source, dw, mode="incremental", batch_id=batch, fail_after=stage)
    assert scalar(dw, "SELECT watermark FROM metadata.checkpoints") == watermark
    assert scalar(dw, "SELECT count(*) FROM dw.fact_sales") == before
    assert (
        scalar(
            dw, "SELECT status FROM metadata.batches WHERE batch_id=:id", {"id": batch}
        )
        == "failed"
    )
    raw_count = scalar(dw, "SELECT count(*) FROM raw.records")
    run(source, dw, batch_id=batch)
    assert scalar(dw, "SELECT count(*) FROM raw.records") == raw_count
    assert scalar(dw, "SELECT count(*) FROM dw.fact_sales") == before + 1
    assert scalar(dw, "SELECT watermark FROM metadata.checkpoints") > watermark


def test_quarantine_duplicates_and_counts(databases, tmp_path):
    source, dw = databases
    run(source, dw)
    fixture = tmp_path / "quality.json"
    with source.connect() as c:
        payload = json.loads(
            c.execute(
                text("SELECT row_to_json(c)::text FROM categories c LIMIT 1")
            ).scalar_one()
        )
    rows = [{"entity": "categories", "payload": payload}] * 2
    rows.extend(json.loads(open("tests/fixtures/invalid.json").read()))
    fixture.write_text(json.dumps(rows))
    watermark = scalar(dw, "SELECT watermark FROM metadata.checkpoints")
    batch = run(source, dw, mode="fixture", fixture=fixture)
    assert (
        scalar(
            dw,
            "SELECT rejected_count FROM metadata.batches WHERE batch_id=:id",
            {"id": batch},
        )
        == 6
    )
    assert (
        scalar(
            dw,
            "SELECT duplicate_count FROM metadata.batches WHERE batch_id=:id",
            {"id": batch},
        )
        == 1
    )
    assert (
        scalar(
            dw,
            "SELECT accepted_count FROM metadata.batches WHERE batch_id=:id",
            {"id": batch},
        )
        == 1
    )
    assert scalar(dw, "SELECT count(*) FROM curated.quarantine") == 6
    assert scalar(dw, "SELECT watermark FROM metadata.checkpoints") == watermark


def test_pending_cancelled_and_multiple_payment_methods(databases):
    source, dw = databases
    with source.begin() as c:
        order = c.execute(
            text("SELECT id FROM orders WHERE status='paid' LIMIT 1")
        ).scalar_one()
        c.execute(
            text(
                "UPDATE payments SET amount=amount/2,method='pix' WHERE order_id=:id AND status='confirmed'"
            ),
            {"id": order},
        )
        c.execute(
            text(
                """INSERT INTO payments SELECT (SELECT max(id)+1 FROM payments),order_id,'credit_card',status,
            (SELECT sum(quantity*unit_price-discount) FROM order_items WHERE order_id=:id)-amount,paid_at,clock_timestamp()
            FROM payments WHERE order_id=:id AND status='confirmed'"""
            ),
            {"id": order},
        )
    run(source, dw)
    assert (
        scalar(
            dw,
            "SELECT count(DISTINCT payment_method) FROM mart_sales.sales WHERE order_id=:id",
            {"id": order},
        )
        == 1
    )
    assert (
        scalar(
            dw,
            "SELECT min(payment_method) FROM mart_sales.sales WHERE order_id=:id",
            {"id": order},
        )
        == "mixed"
    )
    assert scalar(
        dw, "SELECT count(DISTINCT order_id) FROM mart_sales.sales"
    ) == scalar(source, "SELECT count(*) FROM orders WHERE status='paid'")


def test_inventory_ratios_and_all_queries(databases):
    from pathlib import Path

    source, dw = databases
    run(source, dw)
    with dw.connect() as c:
        for file in sorted(Path("queries").glob("*/*.sql")):
            assert c.execute(text(file.read_text())).returns_rows
        rows = (
            c.execute(text("SELECT * FROM mart_inventory.current_stock"))
            .mappings()
            .all()
        )
        for row in rows:
            days = (
                c.execute(
                    text(
                        """SELECT quantity FROM mart_inventory.history WHERE product_id=:id
                AND reference_date BETWEEN :day-29 AND :day"""
                    ),
                    {"id": row["product_id"], "day": row["reference_date"]},
                )
                .scalars()
                .all()
            )
            outbound = c.execute(
                text(
                    """SELECT coalesce(sum(outbound_units),0) FROM mart_inventory.movements
                WHERE product_id=:id AND movement_date BETWEEN :day-29 AND :day"""
                ),
                {"id": row["product_id"], "day": row["reference_date"]},
            ).scalar_one()
            average = Decimal(sum(days)) / len(days)
            assert row["observed_days"] == len(days) == 30
            assert abs(row["average_stock_30d"] - average) < Decimal(".0000001")
            if average:
                assert abs(row["turnover_30d"] - outbound / average) < Decimal(
                    ".0000001"
                )
            if outbound:
                expected = Decimal(row["quantity"]) * len(days) / outbound
                assert abs(row["coverage_days"] - expected) < Decimal(".0000001")
            else:
                assert row["coverage_days"] is None


def test_no_attribute_change_does_not_create_scd_version(databases):
    source, dw = databases
    run(source, dw)
    with source.begin() as c:
        c.execute(text("UPDATE products SET price=price WHERE id=1"))
    run(source, dw, mode="incremental")
    assert scalar(dw, "SELECT count(*) FROM dw.dim_product WHERE product_id=1") == 1


def test_source_constraints_remain_enabled(databases):
    from sqlalchemy.exc import IntegrityError

    source, _ = databases
    for sql in [
        "UPDATE order_items SET quantity=-1 WHERE id=1",
        "UPDATE order_items SET product_id=999999 WHERE id=1",
        "UPDATE products SET name=NULL WHERE id=1",
    ]:
        with pytest.raises(IntegrityError), source.begin() as c:
            c.execute(text(sql))


def test_failed_extraction_does_not_advance_checkpoint(databases, monkeypatch):
    import importlib

    module = importlib.import_module("src.pipelines.run")
    source, dw = databases
    run(source, dw)
    watermark = scalar(dw, "SELECT watermark FROM metadata.checkpoints")

    def unavailable(*args, **kwargs):
        raise ConnectionError("Origem indisponível para teste")

    monkeypatch.setattr(module, "extract", unavailable)
    batch = str(uuid.uuid4())
    with pytest.raises(ConnectionError):
        run(source, dw, mode="incremental", batch_id=batch)
    assert (
        scalar(
            dw, "SELECT status FROM metadata.batches WHERE batch_id=:id", {"id": batch}
        )
        == "failed"
    )
    assert scalar(dw, "SELECT watermark FROM metadata.checkpoints") == watermark
    assert (
        scalar(dw, "SELECT count(*) FROM raw.records WHERE batch_id=:id", {"id": batch})
        == 0
    )


def test_insufficient_confirmed_payment_is_excluded(databases):
    source, dw = databases
    with source.begin() as c:
        oid = c.execute(
            text("SELECT id FROM orders WHERE status='paid' LIMIT 1")
        ).scalar_one()
        c.execute(
            text(
                "UPDATE payments SET amount=0 WHERE order_id=:id AND status='confirmed'"
            ),
            {"id": oid},
        )
    run(source, dw)
    assert (
        scalar(dw, "SELECT count(*) FROM dw.fact_sales WHERE order_id=:id", {"id": oid})
        > 0
    )
    assert (
        scalar(
            dw, "SELECT count(*) FROM mart_sales.sales WHERE order_id=:id", {"id": oid}
        )
        == 0
    )
