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

## Arquitetura do projeto

O projeto separa a entrega do conteúdo estático e o recebimento das requisições em dois
contêineres Nginx, orquestrados pelo Docker Compose. O navegador acessa o proxy reverso,
que encaminha as requisições ao serviço responsável pelo site.

```mermaid
flowchart LR
    navegador["Navegador"] -->|"HTTP · localhost:8080"| proxy["proxy · Nginx · porta 80"]
    subgraph rede["Rede padrão do Docker Compose"]
        proxy -->|"HTTP · site:80"| site["site · Nginx · porta 80"]
        site --> arquivos["index.html e assets/styles.css"]
    end
```

| Componente | Responsabilidade |
| --- | --- |
| `index.html` e `assets/styles.css` | Definem o conteúdo, o visual e a adaptação da página a diferentes tamanhos de tela, sem JavaScript ou framework de frontend. |
| `Dockerfile` | Constrói a imagem do serviço `site` a partir de `nginx:stable-alpine`, copiando o HTML, o CSS e a configuração do servidor de origem. |
| `nginx/site.conf` | Serve os arquivos em `/usr/share/nginx/html`, retorna `404` para caminhos inexistentes e expõe `/health` com resposta `200` e texto `ok`. |
| `nginx/default.conf` | Configura o serviço `proxy` para encaminhar requisições a `http://site:80`, repassar cabeçalhos de origem e incluir `X-Projeto-Proxy: ativo` nas respostas. É montado no contêiner somente para leitura. |
| `docker-compose.yml` | Define os serviços, a verificação de saúde, a dependência de inicialização e a porta de acesso local. |

Ao abrir `http://localhost:8080/`, o navegador envia a requisição à porta `8080` do host,
mapeada para a porta `80` do proxy. O proxy encontra o serviço `site` pelo DNS interno do
Docker Compose e encaminha a requisição. O Nginx de origem retorna o HTML; o navegador
solicita o CSS pelo mesmo caminho. As respostas passam novamente pelo proxy.

Apenas o proxy publica uma porta no host, vinculada a `127.0.0.1`. O serviço `site` fica
acessível pela rede do Compose, sem porta publicada. Na inicialização, o proxy aguarda
o `site` passar no healthcheck, que consulta `/health` dentro do contêiner. Essa
verificação indica que o servidor de origem responde, mas não valida todo o conteúdo
da página nem garante a disponibilidade contínua do proxy.


## Integração contínua (CI)

O workflow `.github/workflows/build.yml` valida e constrói o projeto num runner temporário; isso não
publica o site nem a imagem num registro. O CI também verifica a resposta de erro quando a
origem para e o retorno do site depois que ela reinicia. A limpeza após falha depende da
disponibilidade do runner e do daemon Docker.

O Dockerfile usa a tag mutável `nginx:stable-alpine`. A versão e o digest efetivamente
usados devem ser registrados após uma execução bem-sucedida do Docker; não se presume
reprodutibilidade idêntica entre builds.
