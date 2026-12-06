# Evidencias en producción · 2026-12-06 (UTC)

Servidor: VM de Azure `sudoku-grupo4` (Standard_B2ats_v2, 2 vCPU AMD EPYC 7763, 1 GB RAM y 2 GB de swap, Ubuntu 24.04, kernel 7.0.0-1020-azure, hipervisor de Microsoft). URL: https://grupo4sudokuuth.bid

| Archivo | Contenido |
|---|---|
| `evidencias.txt` | Salida de `scripts/evidencias.sh`: ISA, CPU, memoria, disco, kernel del host y del contenedor, Docker, imágenes y capas, servicios, procesos, redes, volúmenes, puertos, firewall, consumo y límites |
| `fallo_controlado.txt` | Base de datos detenida → síntoma, evidencia, causa, corrección y verificación |
| `respaldo_recuperacion.txt` | Respaldo, borrado de un usuario, restauración y comprobación |
| `carga_ab/` | Seis corridas de ApacheBench (`scripts/prueba_carga.sh`) desde una PC en Honduras, fuera del servidor |
| `stats_carga_*.txt` | `docker stats` cada 2 s durante la prueba de carga (`scripts/monitorear.sh`) |
| `stats_generacion_*.txt` | `docker stats` mientras `generar_sudokus --cantidad 150` creaba 450 tableros (caso S6) |

## Arquitectura (7.1)

- ISA `x86_64`. Hay 2 vCPU y el hipervisor es de Microsoft (Hyper-V).
- El contenedor web informa el mismo kernel que el host (`7.0.0-1020-azure`). Los contenedores comparten el kernel; no son máquinas virtuales.
- En el host solo escuchan los puertos 22, 80 y 443. PostgreSQL no publica puertos: vive en la red interna `backend`, y el 5432 no responde desde fuera.
- El contenedor web tiene un límite de 1 CPU (`NanoCpus=1000000000`) y de 512 MB de memoria.

## Prueba de carga (7.2)

`ab -n 300` contra `/clasificacion/?nivel=facil`, por HTTPS y sin keep-alive: cada solicitud abre su propia conexión TLS.

| Concurrencia | Corrida | Solicitudes/s | Tiempo medio (ms) | Fallidas |
|---|---|---|---|---|
| 10 | 1 | 37,57 | 266,2 | 0 |
| 10 | 2 | 37,04 | 270,0 | 0 |
| 10 | 3 | 37,09 | 269,6 | 0 |
| 20 | 1 | 8,33 | 2400,2 | 0 |
| 20 | 2 | 68,76 | 290,9 | 0 |
| 20 | 3 | 70,06 | 285,5 | 0 |

Consumo pico durante la prueba:

| Contenedor | CPU | Memoria |
|---|---|---|
| web | 68 % (límite de 100 %) | 145 MB de 512 MB |
| db | 9 % | 39 MB |
| proxy | 19 % | 22 MB |

**Interpretación**

- **Conexión:** según `ab`, el tiempo de conexión (TCP + TLS) es de unos 160 ms y la espera de la respuesta de unos 100 ms. Ambos incluyen la ida y vuelta de la red entre Honduras y Chicago, que es de unos 80 ms. El tiempo de trabajo del servidor es solo una parte de ese total.
- **El cuello de botella es la latencia, no el servidor:** con 10 clientes salen unas 37 solicitudes/s, y 10 ÷ 0,27 s ≈ 37. Al duplicar a 20 clientes el rendimiento casi se duplica (unas 70 solicitudes/s) con el mismo tiempo por solicitud.
- **Margen de capacidad:** con 20 clientes, web llega al 68 % de CPU. Los 3 trabajadores de Gunicorn y el límite de 1 CPU todavía tienen margen.
- **Corrida -c 20 n.º 1:** el 2 % de las solicitudes tardó unos 32 s, y todo ese tiempo fue de *conexión* (el procesamiento máximo fue de 188 ms). Unos 32 s coinciden con los reintentos de SYN de TCP (1 + 2 + 4 + 8 + 16 s): se perdieron paquetes de apertura de conexión en la red, al inicio de la ráfaga. El kernel del servidor no registró avisos de *SYN flooding*, y las corridas 2 y 3 no repitieron el problema.

## Fallo controlado (7.3)

1. **Estado normal:** `/salud/` responde 200 en 50 ms.
2. **Fallo provocado:** `docker compose stop db`.
3. **Síntoma:** `/salud/` responde 503 y `/clasificacion/` responde 500.
4. **Evidencia:**
   - `docker compose ps` muestra `db  Exited (0)`.
   - Los logs de web muestran `OperationalError: failed to resolve host 'db'`.
5. **Causa:** el contenedor de la base está detenido; Docker retira su nombre del DNS interno y web no puede conectarse.
6. **Corrección:** `docker compose start db`.
7. **Verificación:** `/salud/` vuelve a responder 200 en 68 ms.

## Respaldo y recuperación (7.4)

1. Antes del respaldo existían los usuarios `admin_grupo4`, `prueba` y `dato_respaldo`.
2. `scripts/respaldar.sh` generó un respaldo de 56 KB con `pg_dump -Fc`, que se copió fuera del servidor con `scp`.
3. Se borró `dato_respaldo` para simular la pérdida de datos.
4. `scripts/restaurar.sh` detuvo web, ejecutó `pg_restore --clean` y volvió a iniciar web.
5. El usuario `dato_respaldo` volvió y `/salud/` respondió 200. Al final se borró el usuario de demostración.

## Generación de tableros vs. juego (caso S6)

`generar_sudokus --cantidad 150` generó 450 tableros:

| Nivel | Promedio por tablero |
|---|---|
| Fácil | 1,05 ms |
| Normal | 6,43 ms |
| Difícil | 13,98 ms |

- **Tiempo total:** 5,37 s de reloj y 3,82 s de CPU.
- **CPU de web:** 0,01 % en reposo y 78,8 % de pico durante la generación, por debajo del límite de 1 CPU.
- **Muestreo:** `docker stats` toma una muestra cada 2 s y la generación duró 5 s, así que el pico real puede ser algo mayor.
