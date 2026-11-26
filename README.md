# Rota Livre — aluguel de carros

Site institucional estático para uma locadora fictícia. A demonstração usa Docker
Compose com um Nginx de origem e um Nginx como proxy reverso. Não oferece reservas,
preços, disponibilidade em tempo real, pagamentos ou publicação pública.

## Pré-requisitos

- Docker Engine 28.0.0 ou mais recente e Docker Compose v2.
- Navegador moderno.
- No Windows, Docker Desktop com o daemon iniciado.

Use uma versão recente do Docker Engine: versões anteriores à 28.0.0 podem permitir que
outros hosts no mesmo segmento de rede L2 alcancem portas publicadas em loopback. A rede
Compose também não é uma barreira de segurança absoluta.

## Iniciar localmente

Na raiz do repositório, confirme os pré-requisitos e valide a configuração. Estes comandos
Docker são os mesmos no Linux e no PowerShell do Windows:

```sh
docker version
docker compose version
docker compose config --quiet
```

Inicie os serviços e confira o estado (também funciona no Linux e no PowerShell):

```sh
docker compose up --build -d
docker compose ps
```

Aguarde o serviço `site` ficar `healthy`. O Nginx `proxy` depende dessa prontidão e é o
único serviço que publica uma porta no host.

Abra `http://localhost:8080/`. Apenas o proxy publica `127.0.0.1:8080`; o site estático
permanece sem porta publicada na rede do Compose.

## Hostname local opcional

`locadora.test` é apenas um hostname reservado para testes; use `localhost` se não precisar
simulá-lo. Os passos para configurar hosts ou testá-lo com `curl --resolve` estão no
[`quickstart.md`](specs/002-site-aluguel-carros/quickstart.md). Cloudflare Registrar e
Cloudflare DNS são opções consideradas para o futuro; nenhum domínio ou DNS público está
configurado.

## Verificações rápidas

No Linux, use `curl`:

```sh
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/health
```

No PowerShell do Windows, use `curl.exe`:

```powershell
curl.exe -i http://127.0.0.1:8080/
curl.exe -i http://127.0.0.1:8080/health
```

Espera-se `200` para a página e `/health`, texto `ok` na rota de saúde e o cabeçalho
`X-Projeto-Proxy: ativo`. O roteiro completo para CSS, 404, responsividade, falha e
recuperação está em
[`specs/002-site-aluguel-carros/quickstart.md`](specs/002-site-aluguel-carros/quickstart.md).

## Diagnóstico e encerramento

O quickstart também centraliza os passos para ausência de pré-requisitos, porta ocupada,
resolução de hostname, erro 502, captura de evidências e encerramento dos serviços.

## Arquitetura e CI

O diagrama, as decisões e os limites da simulação estão em
[`docs/architecture.md`](docs/architecture.md). O workflow
`.github/workflows/build.yml` valida e constrói o projeto num runner temporário; isso não
publica o site nem a imagem num registro. Consulte o histórico do GitHub Actions antes de
descrever qualquer execução como concluída. O CI também verifica a resposta de erro quando a
origem para e o retorno do site depois que ela reinicia. A limpeza após falha depende da
disponibilidade do runner e do daemon Docker.

O Dockerfile usa a tag mutável `nginx:stable-alpine`. A versão e o digest efetivamente
usados devem ser registrados após uma execução bem-sucedida do Docker; não se presume
reprodutibilidade idêntica entre builds.

Os dados de contato e categorias são ilustrativos; não representam oferta, disponibilidade,
preço ou canal de atendimento real.
