"""Configuração por ambiente, sem senhas embutidas no código."""

import logging
import json
import os
import time
from sqlalchemy import create_engine, URL, text
from sqlalchemy.exc import OperationalError


class JsonFormatter(logging.Formatter):
    def format(self, record):
        return json.dumps(
            {
                "timestamp": self.formatTime(record),
                "level": record.levelname,
                "message": record.getMessage(),
            },
            ensure_ascii=False,
        )


def setup_logging():
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)


def engine_for(prefix):
    url = URL.create(
        "postgresql+psycopg",
        username=os.environ[f"{prefix}_USER"],
        password=os.environ[f"{prefix}_PASSWORD"],
        host=os.environ[f"{prefix}_HOST"],
        port=int(os.getenv(f"{prefix}_PORT", "5432")),
        database=os.environ[f"{prefix}_DB"],
    )
    return create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 5})


def connect_retry(engine, attempts=3):
    for attempt in range(attempts):
        try:
            connection = engine.connect()
            connection.execute(text("SELECT 1"))
            connection.commit()
            return connection
        except OperationalError:
            logging.warning("connection_retry attempt=%s", attempt + 1)
            if attempt + 1 == attempts:
                raise
            time.sleep(2**attempt)
