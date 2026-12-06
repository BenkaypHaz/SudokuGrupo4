#!/usr/bin/env bash
# Prueba de carga sencilla y reproducible (sección 7.2). Se ejecuta DESDE UNA COMPUTADORA
# FUERA DEL SERVIDOR y solo contra el servidor del propio grupo.
# Requiere ApacheBench:  sudo apt install apache2-utils
# Uso:  scripts/prueba_carga.sh https://grupo4.ejemplo.edu
# Mientras corre, en el servidor:  scripts/monitorear.sh 120 carga
set -euo pipefail

base="${1:?Uso: scripts/prueba_carga.sh https://tu-dominio}"
url="${base%/}/clasificacion/?nivel=facil"
carpeta="resultados_carga_$(date +%F_%H%M)"
mkdir -p "$carpeta"
resumen="$carpeta/resumen.csv"
echo "concurrencia,corrida,solicitudes_por_segundo,tiempo_medio_ms,fallidas" > "$resumen"

for concurrencia in 10 20; do
  for corrida in 1 2 3; do
    archivo="$carpeta/ab_c${concurrencia}_${corrida}.txt"
    echo "→ ab -n 300 -c $concurrencia (corrida $corrida)"
    ab -n 300 -c "$concurrencia" "$url" > "$archivo" 2>&1
    rps=$(awk '/Requests per second/ {print $4}' "$archivo")
    medio=$(awk '/Time per request/ && /\(mean\)/ {print $4; exit}' "$archivo")
    fallidas=$(awk '/Failed requests/ {print $3}' "$archivo")
    echo "$concurrencia,$corrida,$rps,$medio,$fallidas" >> "$resumen"
    sleep 5
  done
done

echo
column -s, -t < "$resumen"
echo "Resultados completos en $carpeta/"
