# Créditos de recursos

Procedencia y licencia de cada recurso que no es código propio del grupo.

## Sonido y música

Los 11 archivos de `juego/static/juego/audio/` se generan por síntesis con `scripts/generar_audio.py` (senos, ondas triangulares y ruido filtrado; semilla fija). No usan muestras de terceros: son obra propia del grupo.

| Archivo | Evento | Autor | Fuente | Licencia |
|---|---|---|---|---|
| `correcto.wav` | Número correcto (acierto suave) | Grupo 4 | `scripts/generar_audio.py` | Propia |
| `error.wav` | Número incorrecto | Grupo 4 | `scripts/generar_audio.py` | Propia |
| `arpegio.wav` | Fila, columna o bloque completo | Grupo 4 | `scripts/generar_audio.py` | Propia |
| `pista.wav` | Pista revelada (sonido mágico) | Grupo 4 | `scripts/generar_audio.py` | Propia |
| `tic.wav` | Quedan 30 s y últimos 10 s (tic de reloj) | Grupo 4 | `scripts/generar_audio.py` | Propia |
| `victoria.wav` | Victoria (fanfarria) | Grupo 4 | `scripts/generar_audio.py` | Propia |
| `derrota.wav` | Derrota, tiempo agotado o abandono (tono descendente) | Grupo 4 | `scripts/generar_audio.py` | Propia |
| `nota.wav` | Escribir una nota con el lápiz | Grupo 4 | `scripts/generar_audio.py` | Propia |
| `musica-facil.wav` | Música en bucle, nivel Fácil (pentatónica mayor, 80 bpm) | Grupo 4 | `scripts/generar_audio.py` | Propia |
| `musica-normal.wav` | Música en bucle, nivel Normal (pentatónica menor, 96 bpm) | Grupo 4 | `scripts/generar_audio.py` | Propia |
| `musica-dificil.wav` | Música en bucle, nivel Difícil (escala japonesa in, 120 bpm) | Grupo 4 | `scripts/generar_audio.py` | Propia |

Para regenerarlos: `python scripts/generar_audio.py`.

## Tipografías

| Recurso | Autor | Fuente | Licencia |
|---|---|---|---|
| Shippori Mincho B1 | FONTDASU | Google Fonts | SIL Open Font License 1.1 |
| Zen Kaku Gothic New | Yoshimichi Ohira | Google Fonts | SIL Open Font License 1.1 |

## Iconos

Los iconos de la barra de herramientas (lápiz, borrador, deshacer, bombilla, altavoz, bandera) son SVG en línea con trazos al estilo de **Lucide** (https://lucide.dev), licencia ISC.

## Código

Todo el código de este repositorio fue escrito por el grupo con apoyo de asistentes de IA, como se declara en `docs/bitacora-ia.md`.
