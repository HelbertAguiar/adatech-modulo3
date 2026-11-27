# Checklist acadêmico e evidências

As marcações abaixo se referem à implementação e às verificações descritas no [relatório de validação](validation-report.md). Não representam uma nota atribuída pela instituição. A especificação acadêmica original foi preservada na raiz.

## Critérios de avaliação

| Critério | Peso | Evidência para o nível avançado |
|---|---|---|
| Clareza do problema | 20% | [Contexto](business-context.md): processos, problemas, necessidades e decisões de negócio |
| Diagrama arquitetural | 20% | [Arquitetura geral](diagrams/architecture.mmd), com atores, camadas, fluxos direcionais e legenda; [justificativa](architecture.md) |
| Identificação dos atores | 15% | [Atores](actors.md): cinco produtores, quatro consumidores e três atores técnicos com responsabilidades, sistemas e finalidade |
| Camadas do DW | 15% | [Arquitetura](architecture.md), [SQL](../database/warehouse/), [pipeline](../src/pipelines/run.py) e testes de publicação/recuperação |
| Data Marts | 15% | [Regras](data-marts.md), [Comercial](../database/warehouse/mart_sales/01-views.sql), [Estoque](../database/warehouse/mart_inventory/01-views.sql) e reconciliação |
| Fluxo de dados | 15% | [Ciclo do pedido](data-lifecycle.md), [diagrama](diagrams/data-lifecycle.mmd), exemplo antes/depois e execução completa |

## Critérios de aceitação

- [x] Negócio contextualizado: [NovaCommerce](business-context.md).
- [x] Problemas identificados e justificados: [necessidades e decisões](business-context.md).
- [x] Produtores e consumidores identificados: [matriz de atores](actors.md).
- [x] Diagrama arquitetural completo e com legenda: [Mermaid](diagrams/architecture.mmd).
- [x] Coleta implementada: [extract.py](../src/ingestion/extract.py), full e incremental executados.
- [x] Processamento implementado: [curate.py](../src/transformations/curate.py), [validation.py](../src/quality/validation.py).
- [x] Raw implementada e justificada: [DDL](../database/warehouse/raw/01-records.sql), [arquitetura](architecture.md).
- [x] Curada implementada e justificada: [DDL](../database/warehouse/curated/01-records.sql), [views tipadas](../database/warehouse/curated/02-typed-views.sql).
- [x] Agregada implementada e justificada: [regras dos marts](data-marts.md), views derivadas do DW.
- [x] DW dimensional implementado: [estrela](../database/warehouse/dw/01-star.sql), [carga](../src/warehouse/load.sql).
- [x] Dois Data Marts especializados: schemas `mart_sales` e `mart_inventory`.
- [x] Dados fictícios gerados: [gerador](../src/generators/synthetic.py), 1.000 clientes/500 produtos/10.000 pedidos executados.
- [x] Pipeline completo executável: [CLI](../src/cli.py), [evidência](validation-report.md).
- [x] Pipeline incremental executável: [demonstração](../src/generators/incremental.py), incremento vazio e incremento com venda executados.
- [x] Indicadores disponibilizados: [consultas](../queries/), [dashboards](dashboards.md).
- [x] Ciclo de vida documentado: [11 etapas e exemplos](data-lifecycle.md).
- [x] Justificativa do DW: [OLTP/OLAP e uso de banco relacional](architecture.md).
- [x] Testes implementados e executados: [suíte](../tests/), [resultados](validation-report.md).
- [x] Ambiente Docker reproduzível: [Compose](../docker-compose.yml), [Dockerfile](../Dockerfile), [lock de dependências](../requirements.lock).
- [x] Guia completo: [README](../README.md), Bash e PowerShell, falhas, reprocessamento, BI e reset.

## Rastreabilidade detalhada dos requisitos

| Requisito | Componentes/documentos | Evidência de validação |
|---|---|---|
| Oito entidades normalizadas, PK/FK/checks | [OLTP](../database/operational/01-schema.sql), [ER](diagrams/operational-model.mmd) | `test_reproducible_and_integrity`, `test_source_constraints_remain_enabled` |
| Seed e 12 meses coerentes | [Gerador](../src/generators/synthetic.py) | `test_reproducible_and_integrity`; carga padrão executada |
| Extração completa/incremental e metadados | [Coleta](../src/ingestion/extract.py), [controle](../database/warehouse/metadata/01-control.sql) | `test_incremental_scd2_and_event_time` |
| Raw original, histórico e sem duplicação no mesmo lote | [Raw](../database/warehouse/raw/01-records.sql) | `test_failure_atomicity_and_resume`, `test_end_to_end_reconciliation_and_idempotency` |
| Deduplicação, nulos, tipos, datas e referências | [Qualidade](../src/quality/validation.py), [Curada](../src/transformations/curate.py) | [Unitários de qualidade](../tests/test_quality.py), `test_quarantine_duplicates_and_counts` |
| Fixtures sem desabilitar integridade OLTP | [Fixture](../tests/fixtures/invalid.json) | `test_source_constraints_remain_enabled`, `test_quarantine_duplicates_and_counts` |
| Cinco dimensões, três fatos e grãos separados | [DW](data-warehouse.md), [modelo](diagrams/dimensional-model.mmd) | Teste ponta a ponta e conferência dos 182.500 snapshots iniciais |
| Chaves substitutas e produto SCD2 | [Carga SQL](../src/warehouse/load.sql) | `test_incremental_scd2_and_event_time`, `test_no_attribute_change_does_not_create_scd_version` |
| Fatos ligados à versão do evento | [Carga SQL](../src/warehouse/load.sql) | Venda nova usa chave nova; vendas anteriores mantêm a anterior |
| Faturamento, descontos e cancelamentos | [Mart comercial](data-marts.md) | `test_end_to_end_reconciliation_and_idempotency`, `test_pending_cancelled_and_multiple_payment_methods` |
| Múltiplos pagamentos sem multiplicar receita | [Agrupamento por pedido](../src/warehouse/load.sql) | `test_pending_cancelled_and_multiple_payment_methods` |
| Pagamentos insuficientes excluídos | [Elegibilidade](data-marts.md) | `test_insufficient_confirmed_payment_is_excluded` |
| Posições, rupturas, movimentos, giro e cobertura | [Mart estoque](../database/warehouse/mart_inventory/01-views.sql) | `test_inventory_ratios_and_all_queries`; saldo reconcilia |
| Checkpoints somente após sucesso | [Pipeline](../src/pipelines/run.py) | `test_failure_atomicity_and_resume` em duas etapas; `test_failed_extraction_does_not_advance_checkpoint` |
| Status, logs, contagens e durações | [Controle](../database/warehouse/metadata/01-control.sql), [logging](../src/config/settings.py) | Metadados consultados após carga e falhas intencionais dos testes |
| Consumo e dois dashboards | [Provisionador](../scripts/provision_metabase.py), [roteiro](dashboards.md) | 11 consultas executadas via API; dashboards abertos no navegador |
| Redes, volumes, ambiente e health checks | [Compose](../docker-compose.yml), [ambiente](../.env.example), [init](../scripts/init-warehouse.sh) | `docker compose config --quiet`, serviços saudáveis, `/api/health` OK |
| Perfil analítico restrito | [Init do DW](../scripts/init-warehouse.sh), [governança](data-quality.md) | Conexão BI real; SELECT em mart permitido e USAGE em Raw negado |
| Dicionário com campos, tipos, chaves, grão e origem | [Dicionário](data-dictionary.md), [gerador](../scripts/generate_dictionary.py) | Gerado a partir dos catálogos PostgreSQL inicializados |
| Linhagem, LGPD, retenção e recuperação | [Governança](data-quality.md), [ciclo](data-lifecycle.md) | IDs de Raw até fatos e documentação de limites explícitos |
| Tecnologias e decisões justificadas | [ADRs](architecture-decisions.md) | Versões fixadas e ambiente construído/testado |

Os nomes `test_*` referem-se a [test_pipeline.py](../tests/test_pipeline.py), salvo onde indicado outro arquivo. Requisitos de produção fora do escopo (CDC completo, exclusões físicas, múltiplos depósitos, devoluções e hardening) estão declarados como limitações, não como funcionalidades implementadas.
