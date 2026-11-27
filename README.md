# NovaCommerce — Arquitetura de Dados

Projeto acadêmico executável: comércio eletrônico → PostgreSQL operacional → coleta batch → Raw → Curada → Data Warehouse dimensional → Data Marts Comercial e Estoque → Metabase.

Implementa geração sintética reprodutível, ingestão completa/incremental, quarentena, produto SCD Type 2, snapshots diários, métricas de execução e retomada idempotente. A especificação original está em [especificacao_projeto01.md](especificacao_projeto01.md). A implementação ocupa a raiz deste repositório para preservar o material existente.

## Início rápido

Pré-requisitos: Git, Docker Engine ou Docker Desktop em execução, Docker Compose v2 ou posterior. Recomendação: 4 GB de RAM disponíveis e 5 GB de disco para imagens/dados. O primeiro build precisa de internet; não há serviço de nuvem obrigatório. Comandos usam os nomes padrão do [ambiente de exemplo](.env.example).

```bash
# Substitua pelo endereço deste repositório; quem já clonou pode pular estas linhas.
git clone <URL_DESTE_REPOSITORIO> adatech-modulo3
cd adatech-modulo3
cp .env.example .env
# Edite .env se necessário; as senhas de exemplo são apenas para desenvolvimento local.
docker compose config --quiet
docker compose build etl
docker compose up -d operational warehouse metabase
docker compose ps
docker compose run --rm etl python -m src.cli generate
docker compose run --rm etl python -m src.cli run --mode full
docker compose run --rm etl python scripts/provision_metabase.py
```

No PowerShell, use `Copy-Item .env.example .env`; os comandos Docker são iguais. Não há necessidade de instalar Python no host. Se alterou usuário/banco nas variáveis, ajuste também os exemplos SQL de conexão abaixo. Scripts de inicialização executam somente quando os volumes estão vazios.

A geração padrão usa seed 42, 1.000 clientes, 10 categorias, 500 produtos e 10.000 pedidos em 2025. Quantidade de itens e tentativas varia com a seed. Exemplo alternativo para um ambiente vazio:

```bash
docker compose run --rm etl python -m src.cli generate --seed 7 --customers 100 --categories 5 --products 50 --orders 1000 --start 2025-01-01
```

O gerador recusa uma origem já populada. Não escolha uma janela futura em relação ao relógio da execução: a extração respeita a fronteira de tempo atual. Consultar ajuda: `docker compose run --rm etl python -m src.cli --help`.

## Consultar resultados

```bash
docker compose exec -T warehouse psql -U nova_etl -d novacommerce_dw -c "SELECT * FROM mart_sales.monthly ORDER BY month;"
docker compose exec -T warehouse psql -U nova_etl -d novacommerce_dw -c "SELECT * FROM mart_inventory.current_stock ORDER BY coverage_days NULLS LAST LIMIT 10;"
docker compose exec -T warehouse psql -U nova_etl -d novacommerce_dw -c "SELECT order_item_id,order_id,quantity,net_amount,eligible FROM dw.fact_sales LIMIT 10;"
docker compose exec -T warehouse psql -U nova_etl -d novacommerce_dw -c "SELECT batch_id,mode,status,extracted_count,accepted_count,rejected_count,duplicate_count,duration_seconds FROM metadata.batches ORDER BY started_at;"
```

Executar um arquivo SQL (Bash):

```bash
docker compose exec -T warehouse psql -U nova_etl -d novacommerce_dw -v ON_ERROR_STOP=1 < queries/sales/kpis.sql
```

PowerShell:

```powershell
Get-Content queries/sales/kpis.sql -Raw | docker compose exec -T warehouse psql -U nova_etl -d novacommerce_dw -v ON_ERROR_STOP=1
```

Resultados medidos com seed 42 na carga inicial: 30.068 itens, 27.373 movimentos, 81.504 registros extraídos e aceitos, nenhuma rejeição e 182.500 snapshots (500 × 365). Os 8.434 pedidos elegíveis totalizam **R$ 19.785.990,76 líquidos** e **R$ 20.556.286,82 brutos**. O estoque final soma 6.718 unidades, com 250 produtos abaixo do mínimo e 15 zerados. Após o incremento demonstrativo, esses números mudam. Consulte o [relatório de validação](docs/validation-report.md).

## Executar o incremental e demonstrar SCD2

```bash
# Sem alteração de origem: deve extrair zero registros.
docker compose run --rm etl python -m src.cli run --mode incremental
# Cria venda confirmada, movimentos, posições e altera o produto 1.
docker compose run --rm etl python -m src.cli demo-increment
docker compose run --rm etl python -m src.cli run --mode incremental
docker compose exec -T warehouse psql -U nova_etl -d novacommerce_dw -c "SELECT product_key,product_id,name,price,valid_from,valid_to,is_current FROM dw.dim_product WHERE product_id=1 ORDER BY valid_from;"
```

O incremento adiciona um pedido e um item, cria outra versão do produto 1 e preserva as chaves históricas das vendas anteriores. Atualiza a referência das 500 posições de estoque. A extração incremental lê somente os registros alterados; as fatos são reconstruídas transacionalmente a partir da Curada para simplificar a correção de fatos tardios. O histórico de snapshots passa a incluir os dias até a data da demonstração.

## Qualidade e recuperação de falhas

```bash
# Seis ocorrências inválidas: devem ir à quarentena, sem alterar o OLTP.
docker compose run --rm etl python -m src.cli run --mode fixture --fixture tests/fixtures/invalid.json
docker compose exec -T warehouse psql -U nova_etl -d novacommerce_dw -c "SELECT entity,reason,payload FROM curated.quarantine ORDER BY raw_id;"
# Falha intencional depois de persistir Raw; exit code diferente de zero é esperado.
docker compose run --rm etl python -m src.cli run --mode incremental --batch-id 11111111-1111-4111-8111-111111111111 --fail-after raw
# Retoma exatamente o mesmo lote e payload, sem reinserir a Raw.
docker compose run --rm etl python -m src.cli run --batch-id 11111111-1111-4111-8111-111111111111
```

Use um UUID novo para repetir a demonstração de falha: um lote já concluído retorna sem executar novamente. Também existe `--fail-after curated`, para verificar rollback da publicação. O checkpoint só avança após sucesso. Os testes mostram duplicatas exatas, falha de conexão simulada e reconciliação de aceitos/rejeitados/duplicados.

Para correções de regras já publicadas, execute uma nova carga `--mode full`. Para recuperar execução interrompida, use o UUID do lote com falha; sua entrada Raw será reaproveitada. Consulte [qualidade e governança](docs/data-quality.md).

## Testes

```bash
docker compose run --rm etl pytest -q
# Somente unitários (não dependem de bancos durante a execução):
docker compose run --rm --no-deps etl pytest -q -m "not integration"
```

A integração cria e remove bancos `test_nova_*` isolados nos dois serviços, sem apagar os dados demonstrativos. O papel administrativo do laboratório tem permissão para isso. Fora do Compose, sem variáveis de conexão, testes de integração são **ignorados**, não aprovados. A evidência da validação utiliza a execução dentro do Compose, sem testes ignorados.

Após modificar código, testes ou SQL, reconstrua a imagem com `docker compose build etl`. Mudanças em DDL de inicialização exigem migração ou reset dos volumes locais. Não há framework de migração nesta versão.

## Metabase e dashboards

Acesse [http://localhost:3000](http://localhost:3000). O comando `docker compose run --rm etl python scripts/provision_metabase.py` cria a conta local, conecta o banco com o perfil restrito de BI e provisiona os dashboards Comercial (6 cartões) e Estoque (5 cartões). O login usa `METABASE_ADMIN_EMAIL` e `METABASE_ADMIN_PASSWORD` do ambiente local. A execução repetida reaproveita os objetos existentes e verifica as 11 consultas. O [roteiro completo](docs/dashboards.md) também permite configurar tudo manualmente. Host do banco: `warehouse`; banco: `novacommerce_dw`; usuário: `nova_bi`; senha: `BI_PASSWORD` definida localmente. Não utilizar as credenciais do OLTP.

```bash
docker compose ps
docker compose logs --tail 50 metabase
docker compose logs --tail 50 warehouse
```

Health checks aguardam PostgreSQL e Metabase. Se a porta 3000 estiver ocupada, altere `METABASE_PORT` e recrie o serviço. Somente HTTP em loopback está exposto; os bancos não publicam portas no host. Mudar `.env` depois de inicializar volumes não altera automaticamente as senhas já gravadas no PostgreSQL.

## Parar e reinicializar

```bash
# Preserva dados e configuração do BI.
docker compose down
# RESET DESTRUTIVO: elimina os volumes locais, inclusive a configuração do Metabase.
docker compose down -v
docker compose up -d operational warehouse metabase
docker compose run --rm etl python -m src.cli generate
docker compose run --rm etl python -m src.cli run --mode full
```

## Organização e documentação

| Local | Conteúdo |
|---|---|
| [database/](database/) | DDL operacional, controle, camadas, estrelas e views Gold |
| [src/](src/) | Configuração, geração, coleta, qualidade, transformação, carga e pipeline |
| [queries/](queries/) | Consultas reproduzíveis dos indicadores |
| [tests/](tests/) | Testes unitários, integração e fixtures de erros |
| [scripts/](scripts/) | Inicialização do DW e geração do dicionário |
| [Contexto](docs/business-context.md) e [atores](docs/actors.md) | Problema, necessidades, responsabilidades |
| [Arquitetura](docs/architecture.md) e [decisões](docs/architecture-decisions.md) | Camadas, justificativas, versões e compromissos |
| [DW](docs/data-warehouse.md) e [Data Marts](docs/data-marts.md) | Grãos, SCD2 e regras de cálculo |
| [Ciclo de vida](docs/data-lifecycle.md) e [qualidade](docs/data-quality.md) | Linhagem, exemplos, recuperação, governança e LGPD |
| [Dicionário](docs/data-dictionary.md) | Todos os campos, tipos, chaves e regras por tabela/view |
| [Diagramas](docs/diagrams/) | Arquitetura, modelo operacional, dimensional e ciclo de vida em Mermaid |
| [Checklist acadêmico](docs/evaluation-checklist.md) | Mapeamento de requisitos às evidências |
| [Relatório de validação](docs/validation-report.md) | Comandos executados, resultados e limites verificados |

Limitações explícitas: um depósito, BRL, sem devoluções/frete/tributos; SCD2 captura versões observadas em lote, não cada alteração intermediária; hard deletes e inserts retroativos não são suportados; extração bloqueia brevemente a escrita; fatos são reconstruídas; snapshots dependem do histórico completo de movimentos. Evoluções possíveis: auditoria/CDC na fonte, publicação por partições, calendário de execuções, backup automatizado, novos depósitos e devoluções. Nenhuma dessas evoluções é necessária para a demonstração local.
