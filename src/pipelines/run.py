"""Raw durável, publicação atômica e checkpoint somente após validação completa."""

import json
import logging
import time
import uuid
from datetime import datetime, timezone
from sqlalchemy import text
from src.config.settings import connect_retry
from src.ingestion.extract import extract, store_raw
from src.transformations.curate import curate
from src.warehouse.load import load_warehouse
from src.marts.refresh import refresh

LOCK_ID = 430031


def run(
    source_engine,
    warehouse_engine,
    mode="full",
    batch_id=None,
    fixture=None,
    fail_after=None,
):
    if mode not in ("full", "incremental", "fixture"):
        raise ValueError("Modo inválido")
    batch_id = str(uuid.UUID(batch_id)) if batch_id else str(uuid.uuid4())
    started = time.monotonic()
    with connect_retry(warehouse_engine) as lock:
        if not lock.execute(
            text("SELECT pg_try_advisory_lock(:id)"), {"id": LOCK_ID}
        ).scalar_one():
            raise RuntimeError("Outro pipeline está em execução")
        lock.commit()
        try:
            with warehouse_engine.begin() as conn:
                existing = (
                    conn.execute(
                        text("SELECT * FROM metadata.batches WHERE batch_id=:id"),
                        {"id": batch_id},
                    )
                    .mappings()
                    .first()
                )
                if existing and existing["status"] == "success":
                    logging.info("batch_already_success batch_id=%s", batch_id)
                    return batch_id
                if existing:
                    mode = existing["mode"]
                    source = existing["source"]
                    conn.execute(
                        text(
                            "UPDATE metadata.batches SET status='running',error=NULL,attempts=attempts+1 WHERE batch_id=:id"
                        ),
                        {"id": batch_id},
                    )
                else:
                    source = "fixture" if mode == "fixture" else "novacommerce_oltp"
                    lower = conn.execute(
                        text(
                            "SELECT watermark FROM metadata.checkpoints WHERE source=:source"
                        ),
                        {"source": source},
                    ).scalar()
                    if mode == "full":
                        lower = None
                    conn.execute(
                        text(
                            """INSERT INTO metadata.batches(batch_id,mode,source,status,lower_bound)
                        VALUES (:id,:mode,:source,'running',:lower)"""
                        ),
                        dict(id=batch_id, mode=mode, source=source, lower=lower),
                    )
            # upper_bound não nulo indica extração concluída, inclusive lotes vazios.
            if not existing or existing["upper_bound"] is None:
                stage_start = time.monotonic()
                if mode == "fixture":
                    if fixture is None:
                        raise ValueError("Informe o arquivo do lote de teste")
                    upper = datetime.now(timezone.utc)
                    content = json.loads(fixture.read_text())
                    rows = [
                        dict(
                            entity=r["entity"],
                            ordinal=i,
                            source_id=str(r["payload"].get("id", "")),
                            payload=json.dumps(r["payload"]),
                            extracted_at=upper,
                        )
                        for i, r in enumerate(content, 1)
                    ]
                else:
                    with warehouse_engine.connect() as conn:
                        lower = conn.execute(
                            text(
                                "SELECT lower_bound FROM metadata.batches WHERE batch_id=:id"
                            ),
                            {"id": batch_id},
                        ).scalar()
                    rows, upper = extract(source_engine, lower)
                with warehouse_engine.begin() as conn:
                    store_raw(conn, batch_id, source, rows)
                    conn.execute(
                        text(
                            "UPDATE metadata.batches SET status='extracted',upper_bound=:upper,extracted_count=:count WHERE batch_id=:id"
                        ),
                        dict(id=batch_id, upper=upper, count=len(rows)),
                    )
                    metric(
                        conn,
                        batch_id,
                        "ingestion",
                        len(rows),
                        time.monotonic() - stage_start,
                    )
            if fail_after == "raw":
                raise RuntimeError("Falha de teste após persistência Raw")
            with warehouse_engine.begin() as conn:
                stage_start = time.monotonic()
                accepted, rejected, duplicates = curate(conn, batch_id)
                metric(
                    conn, batch_id, "curated", accepted, time.monotonic() - stage_start
                )
                if fail_after == "curated":
                    raise RuntimeError("Falha de teste após Curada")
                stage_start = time.monotonic()
                count = load_warehouse(conn)
                metric(conn, batch_id, "dw", count, time.monotonic() - stage_start)
                stage_start = time.monotonic()
                count = refresh(conn)
                metric(conn, batch_id, "marts", count, time.monotonic() - stage_start)
                batch = (
                    conn.execute(
                        text("SELECT * FROM metadata.batches WHERE batch_id=:id"),
                        {"id": batch_id},
                    )
                    .mappings()
                    .one()
                )
                if accepted + rejected + duplicates != batch["extracted_count"]:
                    raise ValueError("Contagem do lote não reconcilia")
                if source == "novacommerce_oltp":
                    conn.execute(
                        text(
                            """INSERT INTO metadata.checkpoints(source,watermark,batch_id)
                        VALUES (:source,:watermark,:id) ON CONFLICT(source) DO UPDATE
                        SET watermark=excluded.watermark,batch_id=excluded.batch_id
                        WHERE excluded.watermark > metadata.checkpoints.watermark"""
                        ),
                        dict(
                            source=source, watermark=batch["upper_bound"], id=batch_id
                        ),
                    )
                conn.execute(
                    text(
                        """UPDATE metadata.batches SET status='success',finished_at=clock_timestamp(),
                    accepted_count=:a,rejected_count=:r,duplicate_count=:d,duration_seconds=:duration,error=NULL
                    WHERE batch_id=:id"""
                    ),
                    dict(
                        a=accepted,
                        r=rejected,
                        d=duplicates,
                        duration=time.monotonic() - started,
                        id=batch_id,
                    ),
                )
            logging.info(
                "pipeline_success batch_id=%s accepted=%s rejected=%s duplicates=%s duration=%.3f",
                batch_id,
                accepted,
                rejected,
                duplicates,
                time.monotonic() - started,
            )
            return batch_id
        except Exception as exc:
            with warehouse_engine.begin() as conn:
                conn.execute(
                    text(
                        "UPDATE metadata.batches SET status='failed',error=:error,finished_at=clock_timestamp(),duration_seconds=:duration WHERE batch_id=:id"
                    ),
                    dict(
                        id=batch_id,
                        error=str(exc)[:2000],
                        duration=time.monotonic() - started,
                    ),
                )
            logging.error(
                "pipeline_failed batch_id=%s error_type=%s",
                batch_id,
                type(exc).__name__,
            )
            raise
        finally:
            lock.execute(text("SELECT pg_advisory_unlock(:id)"), {"id": LOCK_ID})
            lock.commit()


def metric(conn, batch_id, stage, rows, elapsed):
    conn.execute(
        text(
            """INSERT INTO metadata.stage_metrics(batch_id,stage,rows_count,elapsed_seconds)
        VALUES (:id,:stage,:rows,:elapsed) ON CONFLICT(batch_id,stage) DO UPDATE
        SET rows_count=excluded.rows_count,elapsed_seconds=excluded.elapsed_seconds"""
        ),
        dict(id=batch_id, stage=stage, rows=rows, elapsed=elapsed),
    )
