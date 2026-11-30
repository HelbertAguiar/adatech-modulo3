#!/bin/sh
# Gera um certificado autoassinado para desenvolvimento local em ./certs.
# Cobre localhost, locadora.test, 127.0.0.1 e ::1. NÃO use em produção.
set -eu

cd "$(dirname "$0")/.."
mkdir -p certs

if [ -f certs/localhost.crt ] && [ -f certs/localhost.key ] && [ "${1:-}" != "--force" ]; then
  echo "certs/localhost.crt já existe. Use --force para regenerar."
  exit 0
fi

SUBJ="/CN=localhost/O=Rota Livre (desenvolvimento)"
SAN="subjectAltName=DNS:localhost,DNS:locadora.test,IP:127.0.0.1,IP:::1"

if command -v openssl >/dev/null 2>&1; then
  openssl req -x509 -nodes -newkey rsa:2048 -sha256 -days 365 \
    -keyout certs/localhost.key -out certs/localhost.crt \
    -subj "$SUBJ" -addext "$SAN" \
    -addext "basicConstraints=critical,CA:FALSE" \
    -addext "keyUsage=critical,digitalSignature,keyEncipherment" \
    -addext "extendedKeyUsage=serverAuth"
else
  # Sem OpenSSL no host: usa uma imagem com o utilitário.
  docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/certs:/certs" alpine/openssl \
    req -x509 -nodes -newkey rsa:2048 -sha256 -days 365 \
    -keyout /certs/localhost.key -out /certs/localhost.crt \
    -subj "$SUBJ" -addext "$SAN" \
    -addext "basicConstraints=critical,CA:FALSE" \
    -addext "keyUsage=critical,digitalSignature,keyEncipherment" \
    -addext "extendedKeyUsage=serverAuth"
fi

chmod 644 certs/localhost.crt
chmod 600 certs/localhost.key
echo "Certificado gerado em certs/localhost.crt (válido por 365 dias)."
