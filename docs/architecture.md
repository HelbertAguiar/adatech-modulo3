# Arquitetura e camadas

O [diagrama geral](diagrams/architecture.mmd) apresenta o percurso dos dados. Há dois servidores PostgreSQL: `operational` (OLTP) e `warehouse` (OLAP), com volumes separados. O serviço `etl` executa Python e o Metabase consulta exclusivamente os Data Marts. Sua base de configuração `metabase` é um banco separado no serviço analítico, com usuário próprio.

| Camada | Implementação | Responsabilidade |
|---|---|---|
| Origem | Oito tabelas relacionais em `public` do OLTP | Integridade de transações, PK/FK, checks e unicidade |
| Coleta | `src/ingestion/extract.py` | Leitura batch completa/incremental, fronteira temporal e metadados |
| Raw / Bronze | `raw.records` | Envelope imutável com conteúdo original JSONB e histórico de lotes |
| Curada / Silver | `curated.records`, views tipadas, `product_versions`, `quarantine` | Contratos, normalização, referências e separação de inválidos |
| DW | Cinco dimensões e três fatos em `dw` | Integração histórica e granularidades explícitas |
| Agregada / Gold | `mart_sales` e `mart_inventory` | Indicadores consistentes derivados do mesmo DW |
| Controle | `metadata.batches`, `checkpoints`, `stage_metrics` | Estado, métricas, retomada e exclusão mútua |
| Consumo | Metabase, SQL | Relatórios e dashboards gerenciais |

## Por que um Data Warehouse?

Um Data Warehouse é definido por sua finalidade analítica, integração, organização e preservação histórica. **Pode ser implementado em um banco relacional, como PostgreSQL.** Não existe oposição entre “DW” e “banco relacional”: a comparação relevante é entre arquiteturas e modelos de uso.

O OLTP privilegia pequenas escritas concorrentes, normalização e consistência das transações. A separação entre categorias, produtos, pedidos, itens e pagamentos reduz redundâncias e anomalias de atualização. O OLAP privilegia leituras amplas, agregações, história e dimensões de análise. Consultas gerenciais no OLTP competiriam por CPU, memória e I/O com o checkout e repetiriam regras de negócio em cada relatório.

Na modelagem dimensional, fatos representam eventos mensuráveis em granularidade fixa; dimensões descrevem os contextos (quem, o quê, quando e como). As dimensões compartilhadas tornam vendas e estoque comparáveis. Cada fato liga-se diretamente às dimensões necessárias; a categoria também é desnormalizada na dimensão produto, sem FK entre dimensões. Trata-se de uma constelação de três estrelas, sem misturar item de pedido com saldo diário.

Os Data Marts são dependentes: especializam o DW integrado para comercial e estoque. Não extraem diretamente do OLTP. A camada Raw conserva evidências e possibilita retomada sem consultar novamente a fonte; a Curada oferece uma interpretação validada; a Gold entrega definições de indicadores prontas para uso.

## Atualização e consistência

A extração lê todas as oito tabelas sob locks SHARE de curta duração. Esses locks aguardam transações de escrita anteriores e impedem escritas durante a captura da fronteira superior e leitura. Assim uma transação que começou antes do checkpoint não fica invisível e perdida entre lotes. O limite de espera é 15 segundos: falhas são registradas e exigem nova execução. O custo é bloquear brevemente escritas na origem; apenas a extração mantém esse lock, nunca o processamento analítico.

As atualizações OLTP recebem `updated_at` do servidor via trigger. Inserts externos devem usar timestamps atuais, nunca retroativos depois da carga inicial. A seleção incremental é `(checkpoint, fronteira_superior]`; uma execução completa lê todo o estado atual. Exclusões físicas não são propagadas: cancelamentos usam estado de pedido. Mudanças intermediárias entre dois batches não são capturadas; para todas as versões, seria necessário CDC ou tabela de auditoria na origem.

Raw e estado de extração são persistidos juntos. Curada, dimensões, fatos, validação dos marts e checkpoint são publicados em uma segunda transação atômica. Falha nessa transação conserva a última publicação válida. Os consumidores nunca veem um DW parcialmente reconstruído. A execução simultânea é impedida por advisory lock. Um processo morto pode deixar o lote `running`; a retomada pelo UUID reavalia e conclui o processamento, sem supor sucesso.

## Escolhas de simplicidade

Batch diário atende decisões de estoque e vendas que toleram atraso de horas. Streaming não resolveria um requisito adicional deste cenário e elevaria custos de implantação. Python contém o fluxo e validações; SQL concentra as junções e agregações. Pandas normaliza timestamps e fusos; Decimal mantém a precisão monetária. A Curada usa um armazenamento JSONB validado e views SQL tipadas por entidade para reduzir DDL duplicado; não há escrita direta de BI nessa camada.

A ingestão e a Curada são incrementais. As fatos são reconstruídas a partir da Curada em cada publicação, de forma idempotente. Essa decisão simplifica correções tardias de pagamentos e reassociação SCD2; não se afirma que todo o custo computacional seja incremental. Snapshots são reconstruídos desde os movimentos completos, incluindo saldo inicial explícito. Views Gold dispensam refresh separado e refletem o último commit do DW.
