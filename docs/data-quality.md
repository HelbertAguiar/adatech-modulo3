# Qualidade, governança e operação

## Contratos e rejeições

O [contrato](../src/config/contracts.py) define os campos e tipos por entidade; o [validador](../src/quality/validation.py) aplica as regras. Não se preenchem chaves ou valores financeiros obrigatórios com zero. `paid_at` pode ser nulo apenas em pagamentos não confirmados; `order_item_id` é opcional em movimentos de recebimento. Strings são aparadas, email normalizado para minúsculas, UF para maiúsculas e datas para UTC. Valores monetários usam Decimal com duas casas e arredondamento half-even, como documentado no contrato de ingestão.

| Problema | Resposta |
|---|---|
| Mesma entidade, ID, atualização e conteúdo no lote | Uma ocorrência aceita; demais contadas como duplicatas |
| Mesma chave/atualização, conteúdos conflitantes | Registro conflitante rejeitado, sem sobrescrever silenciosamente |
| Nulo obrigatório, data impossível ou sem fuso | Quarentena |
| FK inexistente | Quarentena após carregar entidades pai |
| Quantidade fracionária, negativa ou zero em item/movimento | Quarentena |
| Preço negativo, infinito, NaN ou desconto acima do bruto | Quarentena |
| Pagamento antes do pedido ou movimento incompatível com item | Quarentena |
| Falta de versão dimensional ou saldo incompatível | Falha da publicação completa, sem avançar checkpoint |

A reconciliação por lote é `extraídos = aceitos + rejeitados + duplicados`. Uma nova observação da mesma chave em outro lote é aceita como observação histórica, mas não duplica a Curada nem as fatos. A idempotência do lote usa `(batch_id, entity, ordinal)` na Raw; a Curada usa `(entity, source_id)`; as fatos usam as chaves de seus eventos.

Fixtures não alteram nem desativam constraints do OLTP. [Lote inválido](../tests/fixtures/invalid.json) contém seis rejeições; os testes adicionam duas cópias de uma categoria válida para provar deduplicação. O teste de integração garante contagens exatas. Uma execução pode terminar com sucesso e rejeições **explicitamente contabilizadas**; uma exceção de etapa termina com `failed`, nunca sucesso silencioso.

## Linhagem e rastreabilidade

Cada registro Raw inclui fonte, entidade, ID da fonte, lote, instante extraído, instante ingerido e payload. A Curada corrente e suas versões de produto apontam para `raw_id`; vendas e movimentos também. Snapshots derivam da série de movimentos do produto e data, com regra em SQL versionado. Para rastrear um snapshot, selecionar movimentos do produto até o fechamento e seguir cada `raw_id`. Não há campo artificial apontando um snapshot acumulado a apenas um movimento.

`metadata.batches` registra status, tentativas, início/fim, duração, contagens, limites de extração e erro. `stage_metrics` registra duração e quantidade da última execução de cada etapa concluída; etapas revertidas não deixam métricas de publicação. Logs JSON vão para stdout/stderr, sem strings de conexão. As três tentativas de conexão têm backoff de 1 e 2 segundos; falhas persistentes propagam erro e exit code não zero. Se o próprio DW estiver indisponível, o erro fica no log e a gravação do status pode ser impossível; o operador deve inspecionar lotes `running` ao recuperar o serviço.

## Acesso e dados pessoais

Apenas a porta HTTP do Metabase é publicada em `127.0.0.1`. Bancos ficam na rede Docker interna. `nova_bi` tem USAGE e SELECT apenas nos schemas Gold; não lê Raw, Curada nem OLTP. `metabase_app` mantém apenas a configuração do Metabase em banco separado. O usuário ETL é administrador no laboratório para inicialização e testes; em produção separar papel de migração, leitura da origem e escrita analítica com mínimo privilégio.

A amostra é exclusivamente sintética, com emails `example.test`. Não carregar dados pessoais reais. Mesmo com dados reais, finalidade, necessidade, minimização, base legal, transparência e atendimento ao titular seriam obrigatórios conforme LGPD. O DW omite email; nome/cidade/UF ainda seriam dados pessoais em cenário real e exigiriam acesso limitado ou pseudonimização. A camada Raw não é exceção às obrigações de eliminação e retenção legal.

## Retenção e recuperação

No laboratório os volumes e o histórico Raw são mantidos até reset explícito; não existe purga automática. Proposta para produção: Raw e quarentena por 90 dias, métricas por 1 ano e DW por 5 anos, sujeitos a finalidade, exigências legais e política aprovada. Como fatos e Curada referenciam Raw, implementar arquivamento e reatribuição de linhagem antes de remover lotes; não executar deletes isolados. Backups devem abranger os dois bancos e a configuração do Metabase; volumes persistentes não substituem backups.

A retomada por UUID preserva o mesmo lote e seus dados. Novo full cria novo lote e reconstrói publicação usando o estado corrente mais versões já capturadas. Hard deletes na fonte não são suportados: usar estados de cancelamento/inativação ou evoluir contrato para tombstones. Reprocessar histórico anterior à captura inicial depende de histórico fornecido pela origem.
