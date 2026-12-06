#!/usr/bin/env bash
# Recupera la base desde un respaldo hecho con scripts/respaldar.sh.
# Uso:  scripts/restaurar.sh respaldos/respaldo_AAAA-MM-DD_HHMM.dump
set -euo pipefail
cd "$(dirname "$0")/.."

archivo="${1:?Uso: scripts/restaurar.sh respaldos/respaldo_AAAA-MM-DD_HHMM.dump}"
if [ ! -s "$archivo" ]; then
  echo "ERROR: no existe o está vacío: $archivo" >&2
  exit 1
fi

read -r -p "Se reemplazarán los datos actuales con $archivo. ¿Continuar? (s/N) " respuesta
[ "$respuesta" = "s" ] || { echo "Cancelado."; exit 1; }

# Se detiene web para que no haya conexiones abiertas mientras se restaura.
docker compose stop web
docker compose exec -T db sh -c \
  'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner' < "$archivo"
docker compose start web

echo "Restauración terminada. Comprueba en /admin/ o en el historial que el dato volvió."
