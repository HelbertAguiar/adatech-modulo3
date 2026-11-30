# Rota Livre — aluguel de carros

Trata-se de um site estático para simular uma locadora. A demonstração usa Docker
Compose com um Nginx de origem e um Nginx como proxy reverso que termina HTTPS (TLS) com
um certificado autoassinado de desenvolvimento. O HTTP em texto claro apenas redireciona
para HTTPS.

## Pré-requisitos

- Docker Engine 28.0.0 ou mais recente e Docker Compose v2.
- Navegador.
- OpenSSL (Linux/macOS/Git Bash) ou Docker, para gerar o certificado de desenvolvimento.
- No Windows, Docker Desktop com o daemon iniciado.


## Iniciar localmente

Na raiz do repositório, confirme os pré-requisitos e valide a configuração. Estes comandos
Docker são os mesmos no Linux e no PowerShell do Windows:

```sh
docker version
docker compose version
docker compose config --quiet
```

Gere o certificado TLS autoassinado (grava `certs/localhost.crt` e `certs/localhost.key`,
ignorados pelo Git; não é necessário repetir enquanto os arquivos existirem):

```sh
./scripts/gen-certs.sh
```

No PowerShell do Windows (sem OpenSSL/sh), gere os mesmos arquivos com Docker:

```powershell
New-Item -ItemType Directory -Force certs | Out-Null
docker run --rm -v "${PWD}/certs:/certs" alpine/openssl req -x509 -nodes -newkey rsa:2048 -sha256 -days 365 `
  -keyout /certs/localhost.key -out /certs/localhost.crt -subj "/CN=localhost" `
  -addext "subjectAltName=DNS:localhost,DNS:locadora.test,IP:127.0.0.1,IP:::1" `
  -addext "basicConstraints=critical,CA:FALSE" -addext "extendedKeyUsage=serverAuth"
```

Inicie os serviços e confira o estado (também funciona no Linux e no PowerShell):

```sh
docker compose up --build -d
docker compose ps
```

Sem o diretório `certs/` o proxy não inicia (o Nginx não encontra o certificado).

Aguarde o serviço `site` ficar `healthy`. O Nginx `proxy` depende dessa prontidão e é o
único serviço que publica portas no host: `127.0.0.1:8443` (HTTPS) e `127.0.0.1:8080`
(HTTP, apenas redirecionamento). O site estático permanece sem porta publicada na rede do
Compose.

Abra `https://localhost:8443/`. Como o certificado é autoassinado, o navegador exibirá um
aviso de segurança; para testar, avance manualmente ou importe `certs/localhost.crt` como
autoridade confiável no sistema/navegador. 

Acessar `http://localhost:8080/` redireciona via código http (`301`) para `https://localhost:8443/`.

### Domínio simulado (opcional)

O certificado também cobre `locadora.test`. Para usá-lo, aponte o nome para a máquina local
no arquivo `hosts` (exige privilégios de administrador) e acesse
`https://locadora.test:8443/`. A entrada a ser adicionada é:

```text
127.0.0.1 locadora.test
```

**Adicionar**

Linux/macOS:

```sh
echo "127.0.0.1 locadora.test" | sudo tee -a /etc/hosts
```

Windows (PowerShell como Administrador):

```powershell
Add-Content -Path C:\Windows\System32\drivers\etc\hosts -Value "127.0.0.1 locadora.test"
```

No WSL, o navegador do Windows usa o `hosts` do Windows, não o `/etc/hosts` do WSL.

**Verificar**

```sh
curl -i --cacert certs/localhost.crt https://locadora.test:8443/health
```

**Remover**

Linux/macOS:

```sh
sudo sed -i.bak '/locadora\.test/d' /etc/hosts
```

(No macOS, o `-i.bak` cria uma cópia de segurança `/etc/hosts.bak`; no Linux também.)

Windows (PowerShell como Administrador):

```powershell
$hosts = "C:\Windows\System32\drivers\etc\hosts"
(Get-Content $hosts) | Where-Object { $_ -notmatch 'locadora\.test' } | Set-Content $hosts
```

Se o navegador continuar usando o endereço antigo, reinicie-o ou limpe o cache de DNS
(`ipconfig /flushdns` no Windows).

## Verificações rápidas

No Linux, use `curl`; `--cacert` faz o `curl` confiar no certificado gerado, sem
desativar a validação TLS:

```sh
curl -i --cacert certs/localhost.crt https://localhost:8443/
curl -i --cacert certs/localhost.crt https://localhost:8443/health
curl -i http://127.0.0.1:8080/
```

No PowerShell do Windows, use `curl.exe` (se ele recusar o certificado por falta de
revogação, acrescente `--ssl-no-revoke`):

```powershell
curl.exe -i --cacert certs/localhost.crt https://localhost:8443/
curl.exe -i --cacert certs/localhost.crt https://localhost:8443/health
curl.exe -i http://127.0.0.1:8080/
```

Espera-se `200` para a página e `/health` via HTTPS, texto `ok` na rota de saúde e o
cabeçalho `X-Projeto-Proxy: ativo`. A requisição HTTP deve retornar `301` com
`Location: https://127.0.0.1:8443/`. Para inspecionar o certificado apresentado:

```sh
openssl s_client -connect localhost:8443 -servername localhost </dev/null 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates -ext subjectAltName
```

## Arquitetura do projeto

O projeto separa a entrega do conteúdo estático e o recebimento das requisições em dois
contêineres Nginx, orquestrados pelo Docker Compose. O navegador acessa o proxy reverso
por HTTPS; o proxy descriptografa o tráfego (terminação TLS) e o encaminha, em HTTP simples
pela rede interna do Compose, ao serviço responsável pelo site.

```mermaid
flowchart TB
    navegador["Navegador"]
    certs[("certs/<br/>certificado autoassinado")]

    subgraph rede["Rede padrão do Docker Compose"]
        proxy["<b>proxy</b><br/>Nginx<br/>portas 443 e 80"]
        site["<b>site</b><br/>Nginx<br/>porta 80"]
        arquivos["index.html e<br/>assets/styles.css"]
        proxy -->|"HTTP · site:80"| site
        site --> arquivos
    end

    navegador -->|"HTTPS<br/>localhost:8443"| proxy
    navegador -.->|"HTTP · localhost:8080<br/>redireciona (301) para HTTPS"| proxy
    certs -.->|"montado somente leitura"| proxy
```

| Componente | Responsabilidade |
| --- | --- |
| `index.html` e `assets/styles.css` | Definem o conteúdo, o visual e a adaptação da página a diferentes tamanhos de tela, sem JavaScript ou framework de frontend. |
| `Dockerfile` | Constrói a imagem do serviço `site` a partir de `nginx:stable-alpine`, copiando o HTML, o CSS e a configuração do servidor de origem. |
| `nginx/site.conf` | Serve os arquivos em `/usr/share/nginx/html`, retorna `404` para caminhos inexistentes e expõe `/health` com resposta `200` e texto `ok`. |
| `nginx/default.conf` | Configura o serviço `proxy`: a porta 80 redireciona (`301`) para HTTPS; a porta 443 termina TLS (TLS 1.2/1.3, HTTP/2), encaminha requisições a `http://site:80`, repassa cabeçalhos de origem (incluindo `X-Forwarded-Proto: https`) e inclui `X-Projeto-Proxy: ativo` nas respostas. É montado no contêiner somente para leitura. |
| `scripts/gen-certs.sh` | Gera o certificado e a chave autoassinados em `certs/` (válidos por 365 dias, para `localhost`, `locadora.test`, `127.0.0.1` e `::1`). |
| `certs/` | Certificado e chave locais, montados somente para leitura no proxy. Ignorados pelo Git e fora do contexto de build do Docker; a chave privada nunca deve ser versionada. |
| `docker-compose.yml` | Define os serviços, a verificação de saúde, a dependência de inicialização, as portas de acesso local e a montagem do certificado. |

Ao abrir `https://localhost:8443/`, o navegador negocia TLS com a porta `8443` do host,
mapeada para a porta `443` do proxy. O proxy encontra o serviço `site` pelo DNS interno do
Docker Compose e encaminha a requisição. O Nginx de origem retorna o HTML; o navegador
solicita o CSS pelo mesmo caminho. As respostas passam novamente pelo proxy.

Apenas o proxy publica portas no host, vinculadas a `127.0.0.1` (`8443` para HTTPS e
`8080` para o redirecionamento HTTP). O serviço `site` fica
acessível pela rede do Compose, sem porta publicada. Na inicialização, o proxy aguarda
o `site` passar no healthcheck, que consulta `/health` dentro do contêiner. Essa
verificação (feita em HTTP, dentro da rede privada) indica que o servidor de origem responde, mas não valida todo o conteúdo
da página nem garante a disponibilidade contínua do proxy.


## Decisões e limites de segurança do HTTPS

- **Terminação TLS no proxy:** o certificado fica só no `proxy`; o tráfego entre `proxy` e
  `site` é HTTP dentro da rede privada do Compose, sem porta exposta ao host.
- **Certificado autoassinado:** adequado apenas a desenvolvimento/demonstração. Em
  produção, use um certificado de uma autoridade confiável (por exemplo, Let's Encrypt) e
  um domínio real nas portas padrão `80`/`443`; ajuste então o redirecionamento em
  `nginx/default.conf`, que hoje fixa a porta `8443` do host.
- **Protocolos:** apenas TLS 1.2 e 1.3.
- **HSTS não é enviado**, para evitar que o navegador "grave" a exigência de HTTPS para
  `localhost` com um certificado não confiável. Em produção, considere
  `add_header Strict-Transport-Security "max-age=31536000" always;`.
- **Segredos:** `certs/` está no `.gitignore` e no `.dockerignore`. Se a chave vazar,
  regenere com `./scripts/gen-certs.sh --force` e reinicie o `proxy`
  (`docker compose restart proxy`).
- **Renovação:** o certificado de desenvolvimento expira em 365 dias; regenere-o e
  reinicie o `proxy`.

## Solução de problemas

| Sintoma | Causa provável e correção |
| --- | --- |
| `proxy` reinicia em loop ou erro de `cannot load certificate` | `certs/` ausente; execute `./scripts/gen-certs.sh` e `docker compose up -d`. |
| Aviso de certificado no navegador / `curl: (60)` | Esperado com certificado autoassinado; use `--cacert certs/localhost.crt` ou importe o certificado. |
| `https://locadora.test:8443/` não resolve | Falta a entrada no arquivo `hosts` (veja "Domínio simulado"). |
| Redirecionamento HTTP vai para uma porta inesperada | O `301` usa sempre a porta `8443`; mantenha o mapeamento do Compose coerente com `nginx/default.conf`. |

## Integração contínua (CI)

O workflow `.github/workflows/build.yml` valida e constrói o projeto num runner temporário; isso não
publica o site nem a imagem num registro. Ele gera um certificado efêmero com
`scripts/gen-certs.sh`, valida as configurações Nginx e testa por HTTPS (confiando no
certificado via `CURL_CA_BUNDLE`, sem `--insecure`) a página, o CSS, `/health`, o `404`, o
cabeçalho `X-Projeto-Proxy`, o redirecionamento `301` de HTTP para HTTPS, a recusa de
TLS 1.1 e a recuperação do proxy quando o `site` é parado e reiniciado.

O Dockerfile usa a tag mutável `nginx:stable-alpine`. A versão e o digest efetivamente
usados devem ser registrados após uma execução bem-sucedida do Docker; não se presume
reprodutibilidade idêntica entre builds.

## Evidencias

Execucao local:
![execucao_local](execucao_local.png)

Execucao action CI no Github
![execucao_action_github](execucao_action_github.png)
