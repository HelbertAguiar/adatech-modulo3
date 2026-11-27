import os
import uuid
from pathlib import Path
import pytest
from sqlalchemy import create_engine, text
from src.config.settings import engine_for
from src.generators.synthetic import generate, load


@pytest.fixture
def databases():
    if not os.getenv("OLTP_HOST") or not os.getenv("DW_HOST"):
        pytest.skip("Configure OLTP_* e DW_*; execute pelo serviço etl do Compose")
    engines = []
    admins = []
    names = []
    for prefix in ("OLTP", "DW"):
        base = engine_for(prefix)
        admin = create_engine(
            base.url.set(database="postgres"), isolation_level="AUTOCOMMIT"
        )
        name = "test_nova_" + uuid.uuid4().hex
        with admin.connect() as conn:
            conn.execute(text(f"CREATE DATABASE {name}"))
        engine = create_engine(base.url.set(database=name))
        engines.append(engine)
        admins.append(admin)
        names.append(name)
        base.dispose()
    try:
        for engine, files in [
            (engines[0], sorted(Path("database/operational").glob("*.sql"))),
            (
                engines[1],
                [
                    f
                    for layer in [
                        "metadata",
                        "raw",
                        "curated",
                        "dw",
                        "mart_sales",
                        "mart_inventory",
                    ]
                    for f in sorted(Path(f"database/warehouse/{layer}").glob("*.sql"))
                ],
            ),
        ]:
            with engine.begin() as conn:
                for file in files:
                    with conn.connection.cursor() as cur:
                        cur.execute(file.read_text())
        load(
            engines[0],
            generate(seed=42, customers=12, categories=3, products=8, orders=30),
        )
        yield engines
    finally:
        for engine, admin, name in zip(engines, admins, names):
            engine.dispose()
            with admin.connect() as conn:
                conn.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
            admin.dispose()
