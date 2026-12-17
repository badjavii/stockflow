#!/usr/bin/env bash
# Genera una configuración local sin versionar secretos ni sobrescribir .env.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

if [[ -e .env || -L .env ]]; then
    printf '%s\n' 'Ya existe .env; se conserva sin cambios. Revisa que sus valores sean válidos.'
    exit 0
fi
command -v openssl >/dev/null || { echo 'Se requiere OpenSSL.' >&2; exit 1; }

umask 077
DB_PASS=$(openssl rand -hex 16)
JWT_KEY=$(openssl rand -hex 32)
ADMIN_PASS=$(openssl rand -hex 12)

# noclobber evita sobrescribir un archivo creado concurrentemente.
set -o noclobber
cat > .env <<EOF
POSTGRES_DB=stockflow
POSTGRES_USER=stockflow
POSTGRES_PASSWORD=$DB_PASS
DATABASE_URL=postgresql+psycopg://stockflow:$DB_PASS@db:5432/stockflow
JWT_SECRET_KEY=$JWT_KEY
JWT_ALGORITHM=HS256
JWT_EXPIRE_MINUTES=60
ADMIN_EMAIL=admin@example.com
ADMIN_PASSWORD=$ADMIN_PASS
API_PORT=8000
DB_PORT=5433
EOF
printf '%s\n' 'Configuración creada en .env. Conserva el archivo en privado.' 'Si ya tienes un volumen PostgreSQL, utiliza sus credenciales originales.'
