# Bitácora de uso de inteligencia artificial

Anexo del informe técnico (sección 9 del enunciado). Herramienta usada: **Claude Code** (Anthropic). Cada integrante debe comprender y poder explicar el código entregado; esta bitácora registra las consultas relevantes y cómo se verificó cada recomendación.

| Fecha | Consulta realizada | Recomendación recibida | Decisión | Verificación realizada |
|---|---|---|---|---|
| 2026-10-07 | Leer el enunciado del Proyecto 4 y proponer la estructura del repositorio | Estructura de la sección 11.1: `config/`, `cuentas/`, `juego/`, `docs/`, Dockerfile, compose, Caddyfile | Incorporada | `manage.py check` sin problemas |
| 2026-10-07 | ¿Cómo generar Sudokus con solución única sin que tarde demasiado? | Backtracking con heurística de mínimos candidatos y máscaras de bits; excavación contando soluciones hasta 2 | Incorporada | Prueba `test_s1_…` y comando `verificar_sudokus` (60 plantillas correctas); 1–15 ms por tablero |
| 2026-10-07 | ¿Cómo evitar que se duplique una jugada o el puntaje si el usuario hace doble clic o se cae la red? | Número de secuencia por jugada, `UniqueConstraint(partida, numero)`, respuesta guardada y bloqueo `select_for_update` | Incorporada con cambios: un número reutilizado con **otra** jugada responde 409 | Pruebas `test_c10_…` (jugada y cierre duplicados) |
| 2026-10-07 | ¿Cómo garantizar que el puntaje se guarde una sola vez? | `UPDATE … WHERE estado = 'EN_CURSO'` como única transición | Incorporada | `test_c10_cierre_idempotente` |
| 2026-10-07 | ¿Cómo controlar el tiempo si el usuario cierra la pestaña? | Tiempo oficial en el servidor, 2 s de gracia, cierre perezoso al consultar | Incorporada | `test_c07_…`, `test_jugada_en_el_margen_de_gracia…`, `test_cierre_perezoso…` |
| 2026-10-07 | ¿Qué significa «se supera el número de errores permitidos»? | Interpretación literal: se pierde con el error permitidos + 1 | Incorporada (documentada en `docs/01-reglas.md`) | `test_s5_…` |
| 2026-10-07 | ¿Cómo dar variedad sin generar más tableros? | Permutar los dígitos de la plantilla con una semilla guardada en la partida | Incorporada | `test_permutar_digitos_conserva_validez_y_unicidad` |
| 2026-10-07 | Healthcheck del contenedor web con `ALLOWED_HOSTS` restringido | Enviar la cabecera `Host` con el primer dominio permitido y eximir `/salud/` de la redirección HTTPS | Incorporada | `docker compose ps` → `web (healthy)` |
| 2026-10-07 | Generar el audio por síntesis | Script en Python puro | **Descartada**: el grupo agregará sus propios sonidos | `CREDITOS.md` lista los archivos esperados |
| 2026-10-07 | Scripts de respaldo y restauración | `pg_dump -Fc` / `pg_restore --clean --if-exists` leyendo las variables dentro del contenedor | Incorporada | Prueba local: usuario borrado tras el respaldo reapareció al restaurar |

| 2026-12-05 | Validar el proyecto contra el enunciado y preparar la presentación | Presentación de 19 diapositivas repartida entre 8 expositores; se detectó que faltaba el despliegue | Incorporada | Revisión contra la lista final (sección 14) |
| 2026-12-05 | ¿Qué proveedor gratuito usar para la VM? | Oracle Cloud Free Tier (A1 ARM) o Azure for Students | Oracle **descartado**: sin capacidad en Bogotá para ninguna forma de VM. Se usó Azure for Students | VM `sudoku-grupo4` creada con `az vm create` |
| 2026-12-05 | `az vm create` fallaba sin mensaje claro | Leer el error real con `az monitor activity-log`; registrar proveedores `Microsoft.Compute`/`Microsoft.Network`, usar una región permitida por la política de estudiante y un tamaño con capacidad (B2ats_v2) | Incorporada | VM en ejecución en North Central US |
| 2026-12-05 | ¿Cloudflare con proxy (nube naranja) o solo DNS? | Solo DNS, para que Caddy obtenga su propio certificado de Let's Encrypt | Incorporada | Certificado emitido por Let's Encrypt; HTTP 308 → HTTPS |
| 2026-12-05 | Preparar la VM de 1 GB | 2 GB de swap, Docker del repositorio oficial, `ufw` con 22/80/443, `PermitRootLogin no` | Incorporada | `evidencias.sh`, `sshd -T`, `ufw status` |
| 2026-12-05 | Prueba de carga desde Windows sin ApacheBench | Ejecutar `ab` dentro del contenedor oficial `httpd:2` | Incorporada | Seis corridas en `docs/evidencias/2026-12-06_azure/carga_ab/` |
| 2026-12-05 | Corrida con solicitudes de ~32 s | Revisar *Connection Times* de `ab`: la demora estaba en la conexión (reintentos de SYN), no en el procesamiento | Documentada en el resumen de evidencias | Procesamiento máximo 188 ms; kernel sin avisos de SYN flooding |
| 2026-12-05 | Script de partida de demostración devolvía 409 por secuencia | El servidor no consume número de secuencia en un rechazo 400; el script sí lo incrementaba | Script corregido (el servidor estaba bien) | Partida repetida: S2, S3, S4, C03, C04, C06, C08 y C10 correctos |
| 2026-12-05 | Crear los 11 archivos de audio | Síntesis en Python puro (`scripts/generar_audio.py`): efectos con envolventes y música pentatónica en bucle sin corte | Incorporada (reemplaza la decisión anterior de agregarlos a mano) | Archivos de 16 bits sin saturación; en producción responden 200 y se decodifican |

## Pendiente de completar por el grupo

Agregar aquí las consultas que hagan cada integrante durante la preparación de la defensa.
