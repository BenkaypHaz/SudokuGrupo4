# Fase 1 · Análisis y reglas del juego (H1)

## 1. Descripción

El jugador completa una cuadrícula de modo que cada fila, columna y bloque contenga cada número una sola vez. Los tableros tienen **solución única** y salen de una biblioteca generada con un comando de Django (`generar_sudokus`) y guardada en PostgreSQL. **Cada número ingresado se verifica en el servidor** contra la solución, que nunca se envía al navegador mientras la partida está en curso.

## 2. Reglas

1. Fácil usa una cuadrícula 6 × 6 (números 1 a 6, bloques de 2 × 3); Normal y Difícil usan 9 × 9 (números 1 a 9, bloques de 3 × 3).
2. Las casillas iniciales (pistas del tablero) no se pueden modificar → respuesta `400 casilla_inicial`.
3. Cada número ingresado se verifica:
   - correcto → queda fijo en azul (no se puede borrar);
   - incorrecto → se rechaza, la casilla sigue vacía y suma **1 error**.
4. Una **pista de ayuda** revela el valor correcto de la casilla vacía que elija el jugador y descuenta 100 puntos.
5. Se gana al completar todas las casillas.
6. Se pierde al **superar** los errores permitidos: con 4 permitidos, el 5.º error termina la partida como `PERDIDA`.
7. Las notas (lápiz) son solo del navegador: no se envían al servidor ni cuentan como jugadas.

## 3. Parámetros por nivel

| Parámetro | Fácil | Normal | Difícil |
|---|---|---|---|
| Cuadrícula | 6 × 6 (36 casillas) | 9 × 9 (81 casillas) | 9 × 9 (81 casillas) |
| Bloques | 2 × 3 | 3 × 3 | 3 × 3 |
| Casillas iniciales | 18 | 36 | 28 |
| Casillas por completar | 18 | 45 | 53 |
| Errores permitidos | 5 | 4 | 3 |
| Pistas de ayuda (costo) | 2 (−100 c/u) | 1 (−100) | Ninguna |
| Resaltar conflictos de fila/columna/bloque | Sí | Sí | No |
| Tiempo límite | 360 s | 900 s | 1200 s |
| Multiplicador | × 1.0 | × 1.5 | × 2.0 |

Los parámetros viven en un solo lugar: `juego/niveles.py`.

### Justificación

- **Fácil** permite aprender las reglas en un tablero pequeño: 18 casillas en 6 minutos son 20 s por casilla.
- **Normal** y **Difícil** usan el tablero clásico; Difícil tiene 8 casillas iniciales menos, lo que exige deducciones encadenadas, no da pistas y no resalta conflictos.
- Un jugador intermedio resuelve un 9 × 9 de 36 pistas en 10 a 15 minutos; 15 y 20 minutos dan margen sin volver trivial el reto.
- Los niveles cambian condiciones reales de juego (tablero, tiempo, errores, ayudas y retroalimentación), no solo colores o nombres.

## 4. Tiempo

- El tiempo oficial es el del servidor: al crear la partida se guardan `inicio_servidor` y `limite_segundos`; cada respuesta incluye los segundos restantes calculados en el servidor.
- Se aceptan jugadas que lleguen hasta **2 s después del límite** (latencia). Si esa jugada no completa el tablero, la partida se cierra como `TIEMPO_AGOTADO`.
- Al agotarse el tiempo la partida termina como `TIEMPO_AGOTADO`, se muestra la solución en gris y se bloquea la cuadrícula.
- Las partidas vencidas se cierran de forma perezosa al consultar una partida, el historial, el perfil o la clasificación. Opcionalmente: `python manage.py cerrar_partidas_vencidas`.
- No hay pausa: en partidas clasificatorias el tiempo nunca se detiene.

## 5. Condiciones de finalización

| Resultado | Estado | Condición | Puntaje |
|---|---|---|---|
| Victoria | `GANADA` | Todas las casillas completas a tiempo | Fórmula |
| Derrota | `PERDIDA` | Se supera el número de errores permitidos | 0 |
| Tiempo agotado | `TIEMPO_AGOTADO` | Pasa el límite (+2 s de gracia) | 0 |
| Abandono | `ABANDONADA` | El jugador abandona o inicia otra partida | 0 |

Después del final el servidor responde **409** a cualquier acción y la interfaz se bloquea.

## 6. Puntuación

```
Puntaje = (1200 + 1 × segundos restantes − 100 × errores − 100 × pistas) × multiplicador
mínimo 100 × multiplicador si gana
```

- Los segundos restantes se calculan con la duración redondeada: `restantes = límite − duración`.
- Los valores intermedios se redondean al entero más cercano (las mitades suben).
- El puntaje se calcula **una sola vez**, en el servidor, en la transición `EN_CURSO → GANADA`.

**Ejemplo (Normal):** 312 s restantes, 2 errores, sin pistas → (1200 + 312 − 200) × 1.5 = **1968**.

## 7. Ejemplo explicado de una partida

1. Nivel Normal (9 × 9, 36 casillas iniciales, 900 s, 4 errores).
2. El jugador selecciona la fila 1, columna 3; en su fila ya están 1, 4, 7 y en su bloque 2, 5, 9, 6, 8: solo queda el 3. Lo ingresa y queda fijo.
3. Prueba un 8 en la casilla (5, 5): el servidor lo rechaza, error 1/4.
4. Completa las 45 casillas faltantes con 2 errores y 312 s restantes. Partida `GANADA` con 1968 puntos.

## 8. Acciones del jugador

| Acción | Computadora | Teléfono | Petición al servidor |
|---|---|---|---|
| Seleccionar casilla | Clic o flechas | Toque | Solo navegador |
| Ingresar número | Teclas 1–9 o teclado en pantalla | Teclado en pantalla | `POST accion {numero, tipo: "numero", f, c, valor}` |
| Pedir pista | Botón Pista | Botón Pista | `POST accion {numero, tipo: "pista", f, c}` |
| Notas | Tecla N | Botón Notas | Solo navegador |
| Borrar / deshacer nota | Supr, Ctrl+Z | Botones | Solo navegador |
| Abandonar | Botón + confirmación | Botón + confirmación | `POST abandonar` |

`f` y `c` van de 0 a n−1; `numero` es el número de secuencia de la jugada.

## 9. Casos de prueba del juego

| ID | Caso | Resultado esperado | Prueba automatizada |
|---|---|---|---|
| S1 | Verificar cada plantilla generada | Una sola solución y sin repeticiones | `test_s1_…`, comando `verificar_sudokus` |
| S2 | Modificar una casilla inicial | Rechazado (400) | `test_s2_…` |
| S3 | Ingresar un número incorrecto | Rechazado y suma 1 error | `test_s3_…` |
| S4 | Ingresar 7 en un tablero 6 × 6 | Respuesta 400 | `test_s4_…` |
| S5 | Superar los errores permitidos | Partida PERDIDA | `test_s5_…` |
| S6 | Medir `generar_sudokus` con `docker stats` | Pico de CPU documentado | Manual (ver `03-despliegue-y-administracion.md`) |

Las pruebas comunes C01–C17 están en la sección 8 del enunciado; las automatizadas se nombran con su ID (`test_c03_…`, `test_c10_…`).
