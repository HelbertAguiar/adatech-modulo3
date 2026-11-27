# Decisões arquiteturais

| Decisão | Justificativa | Consequência / alternativa futura |
|---|---|---|
| PostgreSQL em dois serviços | Uma tecnologia conhecida atende OLTP e DW; isolamento de carga | Mais armazenamento local; evolução para recursos separados |
| Batch diário manual | Decisões toleram até um dia de atraso | Agendamento externo pode invocar o mesmo CLI |
| Raw JSONB append-only por lote | Preserva campos e valores extraídos, facilita auditoria | JSONB não preserva espaços nem ordem de chaves; não é cópia binária |
| Curada JSONB validada + views tipadas | Um contrato de validação por entidade, consultas com tipos concretos | Para escrita concorrente ampliar constraints ou usar tabelas relacionais físicas |
| PK de Raw por lote, entidade e ordinal | Retomada do mesmo lote não reinsere dados; duplicatas de entrada continuam auditáveis | Novas cargas full geram histórico Raw adicional legítimo |
| SCD2 de produto | Conserva atributos observados e associação temporal dos fatos | Sem CDC, versões entre extrações podem não ser vistas |
| Dimensão categoria e cliente Type 1 | Simplifica análise por classificação e cadastro atuais | Renomeações dessas dimensões reescrevem descrição histórica |
| Estoque diário derivado de movimentos | Permite 12 meses de histórico já na demonstração | Exige movimentos completos e saldo inicial explícito; não é observação física diária |
| Rebuild das fatos em transação | Corrige eventos tardios e mantém idempotência | Custo proporcional ao histórico; otimizar partições quando necessário |
| Gold com views | Mesma regra de negócio, sem refresh manual | Consultas recalculam agregações; materializar quando volume justificar |
| Pagamentos por pedido antes dos itens | Evita receita multiplicada por tentativas | Rateio financeiro real por método não é implementado; pedidos mistos usam `mixed` |
| Locks curtos na extração | Fecha lacuna de timestamps com commits tardios | Bloqueio breve de escrita; CDC como evolução |
| Metabase com script e roteiro | API da versão fixada permite configuração local repetível | Credenciais locais via ambiente; roteiro manual para outras versões |

## Versões selecionadas

| Tecnologia | Versão | Responsabilidade |
|---|---|---|
| Docker Engine | 29.10.0 no ambiente de validação | Containers; requer Engine com Compose v2+ |
| Docker Compose | 5.8.0 no ambiente de validação | Rede, volumes, dependências e health checks |
| PostgreSQL | 16.6, imagem bookworm | Origem, DW e banco de configuração do BI |
| Python | 3.12.8 slim | Ambiente reproduzível do pipeline |
| SQLAlchemy | 2.0.36 | Conexões e transações |
| psycopg | 3.2.3 | Driver PostgreSQL |
| Pandas | 2.2.3 | Normalização temporal |
| Faker | 33.1.0 | Dados exclusivamente fictícios |
| Pytest | 8.3.4 | Testes unitários e integração |
| Metabase | 0.51.6 | Consultas SQL e dashboards locais |
| Mermaid | Sintaxe flowchart/ER | Diagramas versionados, renderizáveis no GitHub/VS Code |

As dependências Python diretas estão em `requirements.txt` e a resolução completa validada está em `requirements.lock`, usada no build. São versões estáveis fixadas para reprodução acadêmica, não uma declaração de que sejam os patches mais recentes. Antes de uma implantação pública, atualizar versões e executar novamente os testes. O primeiro build/pull requer internet para baixar imagens e pacotes; depois, a execução não depende de serviços externos.
