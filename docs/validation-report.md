# Relatório de implementação e validação

Validação realizada em **27/11/2026**, no ambiente local Linux com Docker Engine 29.10.0 e Compose 5.8.0. PostgreSQL 16.6, Python 3.12.8 e Metabase 0.51.6 foram efetivamente inicializados. Nenhum teste de integração foi substituído por SQLite ou por um resultado presumido.

## Solução entregue

Dois serviços PostgreSQL fisicamente separados; origem normalizada com oito entidades; coleta batch completa/incremental; Raw histórica; Curada com contratos, views tipadas e quarentena; cinco dimensões, produto SCD2 e três fatos; dois Data Marts; consultas SQL; dois dashboards provisionados no Metabase; documentação em português, dicionário extraído dos catálogos e quatro diagramas Mermaid.

Arquivos implementados por responsabilidade:

| Grupo | Arquivos |
|---|---|
| Infraestrutura | [Compose](../docker-compose.yml), [Dockerfile](../Dockerfile), [ambiente de exemplo](../.env.example), [dependências](../requirements.txt), [lock completo](../requirements.lock), [init analítico](../scripts/init-warehouse.sh) |
| Bancos | [DDL operacional](../database/operational/01-schema.sql), [schemas analíticos](../database/warehouse/) |
| Aplicação | [CLI](../src/cli.py), [configuração](../src/config/), [geradores](../src/generators/), [ingestão](../src/ingestion/), [qualidade](../src/quality/), [transformações](../src/transformations/), [DW](../src/warehouse/), [marts](../src/marts/), [pipeline](../src/pipelines/) |
| Consumo | [SQL](../queries/), [provisionador Metabase](../scripts/provision_metabase.py), [roteiro](dashboards.md) |
| Evidências | [Testes](../tests/), [diagramas](diagrams/), [dicionário](data-dictionary.md), [checklist acadêmico](evaluation-checklist.md) |

O arquivo original de especificação foi preservado. A configuração de exclusões Git foi ampliada para manter credenciais locais, caches e bytecode fora do repositório. A pasta de projeto está na raiz, evitando aninhamento desnecessário.

## Comandos executados e resultados

| Verificação | Resultado observado |
|---|---|
| `docker compose config --quiet` | Configuração válida |
| `docker compose build etl` | Imagem construída com todas as dependências |
| `docker compose up -d operational warehouse metabase` | Três serviços em estado healthy |
| `GET http://localhost:3000/api/health` | HTTP 200, `status=ok` |
| `python -m src.cli generate` dentro do serviço ETL | Carga padrão completa, seed 42 |
| `python -m src.cli run --mode full` | Sucesso, 81.504 aceitos, zero rejeições, aproximadamente 47,4 s |
| `python -m src.cli run --mode incremental` sem alterações | Sucesso, zero extraídos, fatos preservadas; aproximadamente 35,9 s devido ao rebuild |
| `python -m src.cli demo-increment` + incremental | Sucesso, 506 registros alterados extraídos, um item novo, produto SCD2 atualizado; aproximadamente 39,8 s |
| `run --mode fixture --fixture tests/fixtures/invalid.json` | Sucesso com seis rejeições explícitas, zero aceitos; origem intacta |
| `python scripts/provision_metabase.py` | Conexão analítica restrita, 2 dashboards, 11 cartões e 11 consultas concluídas |
| Segunda execução do provisionador | Mesmos IDs de banco e dashboards; sem duplicação |
| Navegador: dashboards Comercial e Estoque | Ambos carregaram os cartões e dados esperados |
| Conexão real como `nova_bi` | SELECT em mart permitido; `has_schema_privilege(...,'raw','USAGE') = false` |
| Parser Mermaid 11.4.1 | Os quatro arquivos `.mmd` passaram na validação de sintaxe |
| Formatação Python | Black 24.10.0 aplicado ao código, scripts e testes |

Os tempos são observações desta máquina, não SLAs. Durante a revisão foi identificada a permanência de `setup-token` na resposta pública do Metabase após configurar o usuário. O provisionador passou a verificar `has-user-setup`; a segunda execução concluiu corretamente. O parser Mermaid e Black foram ferramentas temporárias de validação, não dependências de execução do projeto.

## Resultados da carga inicial

| Entidade ou indicador | Valor |
|---|---:|
| Clientes | 1.000 |
| Categorias | 10 |
| Produtos | 500 |
| Pedidos | 10.000 |
| Itens / linhas em fact_sales | 30.068 |
| Tentativas de pagamento | 12.053 |
| Posições operacionais | 500 |
| Movimentações | 27.373 |
| Registros Raw aceitos | 81.504 |
| Snapshots diários | 182.500 |
| Itens elegíveis | 25.401 |
| Pedidos elegíveis | 8.434 |
| Receita bruta elegível | R$ 20.556.286,82 |
| Receita líquida elegível | R$ 19.785.990,76 |
| Saldo final em unidades | 6.718 |
| Produtos críticos | 250 |
| Produtos zerados | 15 |

Após o incremento demonstrativo: 30.069 linhas em `fact_sales`, 8.435 pedidos elegíveis e R$ 19.786.849,76 líquidos. O produto 1 mudou de R$ 858 para R$ 859; há duas versões, com fim/início coincidentes e apenas uma atual. O novo item usa a nova versão. A referência de estoque avançou para 27/11/2026, resultando em 348.000 snapshots. Os saldos dos dias sem movimentação são carregados por continuidade, como definido na metodologia.

## Testes automatizados

A suíte completa foi executada no serviço ETL contra bancos PostgreSQL isolados: **23 testes aprovados, nenhuma falha e nenhum teste ignorado**. A última rodada, após reconstruir a imagem com o código final, levou 20,48 segundos; durações variam com a concorrência local. Os testes criam bancos `test_nova_*` e os removem ao final.

| Grupo | O que foi verificado |
|---|---|
| Gerador | Seed determinística, tamanho, 12 meses, referências, pagamento/itens e saldo não negativo a cada movimento |
| Qualidade | Oito entradas inválidas parametrizadas, normalização UTC/moeda/quantidade, referências inexistentes |
| Ponta a ponta | Receita da origem × mart, contagem de fatos, estoque × movimentos × snapshots, marts × DW |
| Idempotência | Mesmo UUID não reinsere Raw; nova full não duplica fatos ou dimensões |
| Incremental e SCD2 | Novo pedido, seleção de registros alterados, histórico preservado, nova chave no fato e incremental vazio |
| Falhas e retomada | Falhas após Raw e após Curada; rollback do DW e checkpoint; retomada pelo UUID |
| Quarentena | Uma aceitação, uma duplicata e seis rejeições no lote de teste, com reconciliação exata |
| Pagamentos | Múltiplas tentativas, múltiplos métodos, cancelados/pendentes e confirmação insuficiente |
| Estoque | Giro/cobertura calculados independentemente e todas as consultas demonstrativas executadas |
| Proteção da origem | Constraints rejeitam quantidade negativa, FK inexistente e campo obrigatório nulo |
| Falha de coleta | Erro de conexão simulado deixa lote failed e checkpoint inalterado |
| SCD sem alteração | UPDATE sem mudança de atributos não gera versão adicional |

Para reproduzir:

```bash
docker compose run --rm etl pytest -q
```

## Limitações e evoluções

- O lote captura estados observados; alterações intermediárias entre extrações não são preservadas. Evolução: auditoria na origem ou CDC.
- A extração usa locks SHARE curtos; a publicação reconstrói fatos e snapshots. Evolução: réplica de leitura, CDC e cargas por partição em volumes maiores.
- Um depósito, moeda BRL, sem frete, tributos, devoluções ou estornos. Evolução: dimensões adicionais e fatos próprias de devolução/custo.
- Deletes físicos e inserts retroativos depois da carga inicial não são capturados de forma geral. Evolução: tombstones e contrato de eventos/auditoria.
- Snapshots históricos são reconstruções a partir de movimentos completos, não inventários físicos observados diariamente. O último dia representa a última posição conhecida, podendo ser provisório até o encerramento do dia.
- Ambiente local usa um papel administrativo para ETL/testes. Evolução: contas distintas para migração, execução e testes, backups e gestão de segredos.
- Provisionamento Metabase é validado na versão fixada; alterações futuras da API podem exigir adaptação. O roteiro manual permanece disponível.
- Não foram executados testes de carga concorrente, recuperação de desastre, renderização em múltiplos navegadores ou em Windows/PowerShell. Os comandos alternativos de PowerShell estão documentados, mas a execução validada foi Bash/Linux.

Os critérios acadêmicos e seus vínculos a código, documentos, diagramas e testes estão no [checklist de avaliação](evaluation-checklist.md). O guia de instalação, consulta, teste, falha, recuperação e reset está no [README](../README.md).
