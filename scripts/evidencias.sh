#!/usr/bin/env bash
# Reúne las evidencias de arquitectura de la tabla 7.1 en un archivo de texto.
# Uso (en el servidor, carpeta del proyecto):  scripts/evidencias.sh
set -uo pipefail
cd "$(dirname "$0")/.."

carpeta="docs/evidencias/$(date +%F_%H%M)"
mkdir -p "$carpeta"
salida="$carpeta/evidencias.txt"

seccion() {
  printf '\n===== %s =====\n$ %s\n' "$1" "$2" >> "$salida"
  bash -c "$2" >> "$salida" 2>&1
}

{
  echo "Evidencias del servidor · $(date '+%F %T %Z') · $(hostname)"
} > "$salida"

seccion "Arquitectura del procesador (ISA)"          "uname -m"
seccion "CPU, vCPU e hipervisor"                     "lscpu"
seccion "Memoria RAM y swap"                         "free -h"
seccion "Almacenamiento"                             "df -h"
seccion "Kernel del host"                            "uname -r"
seccion "Kernel visto desde el contenedor web"       "docker compose exec -T web uname -r"
seccion "Sistema operativo"                          "cat /etc/os-release"
seccion "Versión de Docker"                          "docker version"
seccion "Imágenes"                                   "docker images"
seccion "Capas de la imagen web"                     "docker history \$(docker compose images -q web | head -1)"
seccion "Servicios del proyecto"                     "docker compose ps"
seccion "Procesos del contenedor web"                "docker compose top web"
seccion "Trabajadores de Gunicorn vistos desde el host" "ps aux | grep [g]unicorn"
seccion "Redes"                                      "docker network ls"
seccion "Red backend (interna)"                      "docker network inspect \$(docker network ls -q --filter name=backend | head -1)"
seccion "Volúmenes"                                  "docker volume ls"
seccion "Puertos publicados en el host"              "ss -tlnp 2>/dev/null | grep -E ':(22|80|443|5432)\\b' || true"
seccion "Firewall"                                   "sudo -n ufw status verbose 2>/dev/null || echo 'ejecutar: sudo ufw status verbose'"
seccion "Consumo de recursos (en reposo)"            "docker stats --no-stream"
seccion "Límites del contenedor web"                 "docker inspect --format 'CPUs={{.HostConfig.NanoCpus}} Memoria={{.HostConfig.Memory}}' \$(docker compose ps -q web)"
seccion "Salud de la aplicación"                     "docker inspect --format '{{.State.Health.Status}}' \$(docker compose ps -q web)"

echo "Evidencias guardadas en $salida"
