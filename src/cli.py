"""Interface única: python -m src.cli --help."""

import argparse
import json
import os
from pathlib import Path
from src.config.settings import engine_for, setup_logging
from src.generators.synthetic import generate, load
from src.generators.incremental import demo_increment
from src.pipelines.run import run


def main():
    parser = argparse.ArgumentParser(
        description="NovaCommerce — geração e pipeline de dados"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    gen = commands.add_parser("generate", help="Gerar dados em uma origem vazia")
    for name, default in [
        ("seed", int(os.getenv("SEED", "42"))),
        ("customers", 1000),
        ("categories", 10),
        ("products", 500),
        ("orders", 10000),
    ]:
        gen.add_argument("--" + name, type=int, default=default)
    gen.add_argument("--start", default="2025-01-01")
    pipeline = commands.add_parser(
        "run", help="Executar ETL ou retomar um lote que falhou"
    )
    pipeline.add_argument(
        "--mode", choices=["full", "incremental", "fixture"], default="full"
    )
    pipeline.add_argument("--batch-id")
    pipeline.add_argument("--fixture", type=Path)
    pipeline.add_argument(
        "--fail-after",
        choices=["raw", "curated"],
        help="Injeção explícita de falha para demonstração",
    )
    commands.add_parser(
        "demo-increment", help="Adicionar venda e alterar produto em uma transação"
    )
    args = vars(parser.parse_args())
    command = args.pop("command")
    setup_logging()
    source = engine_for("OLTP")
    if command == "generate":
        result = load(source, generate(**args))
    elif command == "demo-increment":
        result = demo_increment(source)
    else:
        result = {"batch_id": run(source, engine_for("DW"), **args)}
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
