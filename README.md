# Sudoku · Proyecto 4 (Arquitectura de Computadoras)

Juego web de Sudoku de un jugador. **El navegador muestra y anima; Django decide**: cada número se verifica en el servidor contra la solución, el tiempo oficial es el del servidor y el puntaje se calcula una sola vez. Se publica con Docker Compose en una VM Linux: Caddy (HTTPS) → Gunicorn + Django 5.2 → PostgreSQL 16.

| | |
|---|---|
| URL pública | https://grupo4sudokuuth.bid |
| Usuario de prueba | `prueba` / `Sudoku-20fa6b6ed56d` |
| Integrantes | José Benkay Zelaya Ham (202410010191) · Jesús Andrés Herrera Velásquez (202010010221) · Dilber Alexander Betanco Ordóñez (202410110206) · Alex Eduardo Moreno Ortez (202330110123) · Noé Rafael Banegas Núñez (202410110014) · Erika Patricia Lagos (201910110345) · Ruth Lizeth Palacios Ordóñez (202410110195) · Yolanda Isamary Godoy Sierra (202410110402) |

## Contenido

| Ruta | Qué hay |
|---|---|
| `juego/sudoku.py` | Algoritmos: backtracking, conteo de soluciones, excavación, huella, permutación |
| `juego/servicios.py` | Reglas de la partida: crear, jugar, abandonar, tiempo, cierre y puntaje |
| `juego/niveles.py` | Parámetros de Fácil, Normal y Difícil |
| `juego/management/commands/` | `generar_sudokus`, `verificar_sudokus`, `cerrar_partidas_vencidas` |
| `juego/static/juego/js/partida.js` | Pantalla de juego: teclado, notas, temporizador, reintentos con el mismo número de jugada |
| `cuentas/` | Registro, perfil y preferencias de audio |
| `compose.yaml`, `Dockerfile`, `Caddyfile`, `.env.example` | Infraestructura |
| `scripts/` | Respaldo, restauración, evidencias, monitoreo y prueba de carga |
| `docs/` | Reglas (fase 1), diseño (fase 2), despliegue y administración, bitácora de IA |

## Ejecución local con Docker (Revisión 2)

Requiere Docker Desktop o Docker Engine con Compose v2.

```bash
cp .env.example .env
```

En `.env`, para probar en la propia computadora: `DOMINIO=localhost`, `DJANGO_ALLOWED_HOSTS=localhost`, `DJANGO_CSRF_TRUSTED_ORIGINS=https://localhost`, `DJANGO_HSTS_SECONDS=0`, y una clave secreta y una contraseña nuevas.

```bash
docker compose build web
docker compose up -d
docker compose exec web python manage.py migrate
docker compose exec web python manage.py collectstatic --noinput
docker compose exec web python manage.py generar_sudokus
docker compose exec web python manage.py createsuperuser
```

Abrir https://localhost y aceptar el certificado local de Caddy.

## Despliegue en la nube

Guía completa: [docs/03-despliegue-y-administracion.md](docs/03-despliegue-y-administracion.md). Resumen:

1. VM Linux con usuario no root, llave SSH, `ufw` con 22/80/443 y Docker Engine del repositorio oficial.
2. Registro DNS del dominio hacia la IP pública.
3. `git clone` del repositorio, `cp .env.example .env` y editar los valores reales.
4. Los mismos comandos de la sección anterior; Caddy obtiene el certificado automáticamente.
5. `docker compose exec web python manage.py check --deploy`.

## Administración

| Tarea | Comando |
|---|---|
| Estado de los servicios | `docker compose ps` |
| Logs | `docker compose logs -f web` · `docker compose logs proxy` |
| Detener / iniciar / reiniciar | `docker compose stop web` · `docker compose start web` · `docker compose restart web` |
| Consumo de recursos | `docker stats --no-stream` · `bash scripts/monitorear.sh 30 etiqueta` |
| Evidencias de la tabla 7.1 | `bash scripts/evidencias.sh` |
| Actualizar conservando datos | `git pull && docker compose build web && docker compose up -d web && docker compose exec web python manage.py migrate` |
| Respaldo | `bash scripts/respaldar.sh` |
| Recuperación | `bash scripts/restaurar.sh respaldos/<archivo>.dump` |
| Persistencia | `docker compose down` (sin `-v`) y `docker compose up -d` |
| Prueba de carga (desde fuera) | `bash scripts/prueba_carga.sh https://grupo4sudokuuth.bid` |
| Pruebas automatizadas | `docker compose exec web python manage.py test` |
| Verificar plantillas (S1) | `docker compose exec web python manage.py verificar_sudokus` |
| Carga de CPU para S6 | `docker compose exec web python manage.py generar_sudokus --cantidad 300` |
| Cerrar partidas vencidas | `docker compose exec web python manage.py cerrar_partidas_vencidas` |

## Desarrollo sin Docker

Usa SQLite y `DEBUG=1`; solo para desarrollo.

```bash
python -m venv venv
venv/Scripts/pip install -r requirements.txt        # Linux/macOS: venv/bin/pip
venv/Scripts/python scripts/servidor_dev.py          # migrar antes con DJANGO_DEBUG=1
```

Primera vez (PowerShell):

```powershell
$env:DJANGO_DEBUG="1"; venv\Scripts\python manage.py migrate; venv\Scripts\python manage.py generar_sudokus
```

## Pruebas

35 pruebas con el framework de Django: algoritmos (S1), reglas (S2–S5), puntaje (C08), tiempo agotado y margen de gracia (C07), recarga (C09), duplicados e idempotencia (C10), bloqueo tras el final (C06), privacidad 404 (C03), clasificación (C11), registro y cierre de sesión (C01, C02), preferencias de audio (C12) y salud.

## Audio

Los archivos de sonido los agrega el grupo. Nombres esperados y tabla de licencias en [CREDITOS.md](CREDITOS.md). Sin ellos el juego funciona en silencio.
