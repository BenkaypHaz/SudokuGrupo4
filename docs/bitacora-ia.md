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

## Pendiente de completar por el grupo

Agregar aquí las consultas que hagan durante el despliegue, la prueba de carga, el fallo controlado y la preparación de la defensa.
