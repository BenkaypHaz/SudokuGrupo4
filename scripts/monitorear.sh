#!/usr/bin/env bash
# Toma "docker stats --no-stream" cada 2 s durante N segundos y lo guarda con marca de tiempo.
# Sirve para la prueba de carga (7.2) y para el caso S6 (generación vs. juego).
# Uso:  scripts/monitorear.sh [segundos] [etiqueta]
#   Terminal 1: scripts/monitorear.sh 30 generacion
#   Terminal 2: docker compose exec web python manage.py generar_sudokus --cantidad 300
set -euo pipefail
cd "$(dirname "$0")/.."

duracion="${1:-30}"
etiqueta="${2:-monitoreo}"
mkdir -p docs/evidencias
salida="docs/evidencias/stats_${etiqueta}_$(date +%F_%H%M%S).txt"
formato='table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}\t{{.NetIO}}\t{{.BlockIO}}\t{{.PIDs}}'

fin=$((SECONDS + duracion))
while [ "$SECONDS" -lt "$fin" ]; do
  echo "--- $(date '+%T')" >> "$salida"
  docker stats --no-stream --format "$formato" >> "$salida"
  sleep 2
done

echo "Muestras guardadas en $salida"
echo "Pico de CPU de web:"
grep -E 'web' "$salida" | awk '{print $2}' | sort -t% -k1 -n | tail -1
