#!/usr/bin/env bash
# Respaldo de PostgreSQL en formato personalizado (pg_dump -Fc).
# Uso (en la carpeta del proyecto, en el servidor):  scripts/respaldar.sh
set -euo pipefail
cd "$(dirname "$0")/.."

mkdir -p respaldos
archivo="respaldos/respaldo_$(date +%F_%H%M).dump"

# Las variables POSTGRES_* se leen dentro del contenedor db (no hace falta cargar .env aquí).
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$archivo"

if [ ! -s "$archivo" ]; then
  echo "ERROR: el respaldo quedó vacío" >&2
  rm -f "$archivo"
  exit 1
fi

echo "Respaldo creado: $archivo ($(du -h "$archivo" | cut -f1))"
echo "Cópialo FUERA del servidor, desde tu computadora:"
echo "  scp $(whoami)@$(hostname -I 2>/dev/null | awk '{print $1}'):$(pwd)/$archivo ."
