# Atores e responsabilidades

| Grupo | Ator | Papel e responsabilidades | Dados produzidos/consumidos | Sistemas | Finalidade |
|---|---|---|---|---|---|
| Produtor | Clientes da plataforma | Cadastrar-se e fazer compras | Cadastro, endereço resumido, pedidos | Plataforma de comércio eletrônico | Adquirir mercadorias |
| Produtor | Operadores de estoque | Registrar recebimento e expedição | Entradas, saídas, posições | Gestão de estoque | Manter disponibilidade e rastreabilidade |
| Produtor | Sistema de comércio eletrônico | Persistir entidades e regras transacionais | Clientes, categorias, produtos, pedidos e itens | PostgreSQL operacional | Executar checkout íntegro |
| Produtor | Sistema de pagamentos | Registrar tentativas e confirmações | Método, valor, estado e data do pagamento | Processamento de pagamentos/OLTP | Confirmar recebimento sem duplicar venda |
| Produtor | Sistema de gestão de estoque | Associar saídas a itens pagos e consolidar saldos | Movimentos e estoque | PostgreSQL operacional | Controlar mercadorias físicas |
| Consumidor | Gestores comerciais | Monitorar desempenho e campanhas | Receita, ticket, ranking, categorias | Metabase / mart_sales | Planejar vendas |
| Consumidor | Gestores de estoque | Monitorar rupturas e reposição | Saldo, mínimo, cobertura e giro | Metabase / mart_inventory | Planejar compras |
| Consumidor | Analistas de dados | Explorar indicadores e verificar coerência | Visões detalhadas e agregadas dos marts | SQL / Metabase | Investigar tendências |
| Consumidor | Diretoria executiva | Acompanhar resultados consolidados | Receita mensal, pedidos e disponibilidade | Dashboards do Metabase | Definir metas e investimentos |
| Técnico | Engenheiro de dados | Evoluir contratos, ETL, testes e monitoramento | Lotes, regras, rejeições e métricas | Python, Raw, Curada e DW | Entregar dados confiáveis |
| Técnico | Administrador de banco de dados | Administrar privilégios, backup e capacidade | Schemas, índices, registros operacionais | PostgreSQL, Docker | Garantir disponibilidade e acesso adequado |
| Técnico | Processos automatizados de ETL | Extrair, validar, integrar e publicar | Dados operacionais, fatos, dimensões, checkpoints | Python / ambos os bancos | Reproduzir o fluxo sem intervenções por registro |

Os sistemas produtores são simulados pelo gerador Python. O projeto não implementa lojas ou gateways externos. O usuário de BI acessa apenas os Data Marts; as credenciais administrativas do laboratório são reservadas à execução e aos testes.
