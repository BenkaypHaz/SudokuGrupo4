# Proyecto 4 — Sudoku (Arquitectura de Computadoras)

Plan de trabajo derivado de `Proyecto-4-ARQ-Sudoku.docx`. Cada fase termina con productos verificables.

## Fase 1 · Análisis y reglas (H1)
- [x] `docs/01-reglas.md`: reglas, parámetros por nivel, justificación, fórmula de puntaje y casos de prueba

## Fase 2 · Diseño (H2 · Revisión 1)
- [x] `docs/02-diseno.md`: pantallas, modelo de datos, rutas, flujo de jugada y diagrama de arquitectura (Mermaid)

## Fase 3 · Implementación del juego (H3)
- [x] Proyecto Django 5.2 (`config/`, apps `cuentas/` y `juego/`)
- [x] `juego/sudoku.py`: backtracking, excavación con conteo de soluciones (corta en 2), huella, permutación de dígitos
- [x] Modelos: `PlantillaSudoku`, `Partida` (UUID, restricción única EN_CURSO), `Movimiento` (único por partida+número)
- [x] Comandos `generar_sudokus`, `verificar_sudokus`, `cerrar_partidas_vencidas`
- [x] Servicio de partida: crear, acción (número/pista), abandonar, tiempo del servidor con 2 s de gracia, cierre perezoso, puntaje una sola vez
- [x] Endpoints JSON: estado, acción (número de secuencia idempotente), abandonar; 400/401/404/409
- [x] Pantalla de juego: cuadrícula, teclado numérico táctil, flechas, notas (lápiz), temporizador, animaciones

## Fase 4 · Usuarios, estadísticas y sonido (H4)
- [x] Registro (correo válido, validadores de contraseña), login, logout por POST
- [x] Perfil con estadísticas por nivel y preferencias de audio guardadas
- [x] Historial paginado, resultado, clasificación pública por nivel (top 10, uno por usuario)
- [x] Controles de volumen/silencio y motor de audio (Web Audio API)
- [x] Archivos de audio sintetizados con `scripts/generar_audio.py` y su fila en `CREDITOS.md` (verificados en producción)

## Fase 5 · Contenerización (H5 · Revisión 2)
- [x] `Dockerfile` (usuario no root), `compose.yaml` (proxy, web, db; red backend interna; pgdata/static; límites; healthchecks), `Caddyfile`, `.env.example`
- [x] Verificar `docker compose up` en local + `manage.py test` dentro del contenedor

## Fase 6–7 · Despliegue, pruebas y recursos (H6–H7)
- [x] Scripts: `respaldar.sh`, `restaurar.sh`, `evidencias.sh`, `monitorear.sh`, `prueba_carga.sh`
- [x] Guía `docs/03-despliegue-y-administracion.md` (servidor, 16 pasos, evidencias, carga, respaldo, fallo controlado)
- [x] Desplegar en la VM (Azure for Students, https://grupo4sudokuuth.bid)
- [x] Evidencias, prueba de carga, fallo controlado, respaldo y caso S6 en la VM → `docs/evidencias/2026-12-06_azure/resumen.md`

## Fase 8 · Documentación (H8)
- [x] `README.md`, `CREDITOS.md`, `docs/bitacora-ia.md`
- [x] Completar en README: URL, usuario de prueba, integrantes
- [x] Presentación (19 diapositivas, 8 expositores) — fuente en `docs/presentacion/deck/`, capturas en `docs/presentacion/capturas/`
- [x] Dominio real en la presentación (despliegue y cierre)
- [x] Números reales de la VM en la presentación (administración y comando)
- [x] Commits de cada integrante: acordado con el ingeniero, no se requiere acción
- [x] Informe técnico PDF (29 páginas): `docs/informe/Informe-Tecnico-Sudoku-Grupo4.pdf`, se regenera con `node docs/informe/generar_pdf.mjs`
- [x] Logo de la UTH en la portada del informe
- [x] Capturas desde el teléfono (candado y pantalla principal) en el informe; C14 retirado por acuerdo con el ingeniero

## Revisión
- 2026-10-07 · Verificado en local:
  - `docker compose up`: db y web *healthy*; HTTPS en https://localhost; HTTP→HTTPS (308); estáticos servidos por Caddy; `/salud/` 200.
  - 35/35 pruebas en PostgreSQL dentro del contenedor y en SQLite local; `makemigrations --check` sin cambios.
  - `check --deploy`: solo W004 (HSTS en 0 en el `.env` local; producción usa 3600).
  - Navegador: registro → elegir nivel → jugar (correcto, incorrecto con conflictos, notas, pista) → abandonar → resultado. 360 px sin desplazamiento horizontal; modo claro y oscuro.
  - Respaldo → borrar usuario → restaurar → el usuario volvió.
  - S6: CPU de web 0,01 % en reposo → 91,5 % generando 450 tableros (límite 1 CPU).
- Decisión de reglas: se pierde al **superar** los errores permitidos (error permitidos + 1).
- 2026-12-05 · Despliegue en producción:
  - Oracle Free Tier (Bogotá) sin capacidad en A1, E4, E5 ni Standard3 → Azure for Students, VM `sudoku-grupo4` Standard_B2ats_v2 (2 vCPU, 1 GB + 2 GB swap) en North Central US.
  - DNS en Cloudflare (A, solo DNS) → Caddy obtuvo certificado Let's Encrypt. HTTP 308 → HTTPS, HSTS 3600, `/salud/` 200, 5432 cerrado desde fuera.
  - ufw 22/80/443, solo llave SSH, sin root por SSH. `check --deploy`: solo W005/W021 (subdominios/preload de HSTS, intencional).
  - Prueba de humo en producción: crear partida, pista, jugada repetida idempotente, abandonar, resultado, historial, clasificación.
  - Credenciales de admin en `.env.credenciales` (local, ignorado por git).
  - Carga con ab (desde PC en Honduras, contenedor httpd:2): ~37 sol/s con -c 10 y ~70 con -c 20, 0 fallidas; web 68 % CPU pico. Límite: latencia de red (~80 ms ida y vuelta), no el servidor.
  - Fallo controlado: stop db → /salud/ 503, logs "failed to resolve host 'db'" → start db → 200. Respaldo 56 KB recuperó un usuario borrado.
