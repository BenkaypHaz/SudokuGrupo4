# Créditos de recursos

Procedencia y licencia de cada recurso que no es código propio del grupo.

## Sonido y música

Pendiente: el grupo agregará los archivos de audio. Cada archivo va en `juego/static/juego/audio/` con estos nombres exactos (el juego funciona en silencio mientras falten):

| Archivo | Evento | Autor | Fuente | Licencia |
|---|---|---|---|---|
| `correcto.wav` | Número correcto (acierto suave) | | | |
| `error.wav` | Número incorrecto | | | |
| `arpegio.wav` | Fila, columna o bloque completo | | | |
| `pista.wav` | Pista revelada (sonido mágico) | | | |
| `tic.wav` | Quedan 30 s y últimos 10 s (tic de reloj) | | | |
| `victoria.wav` | Victoria (fanfarria) | | | |
| `derrota.wav` | Derrota, tiempo agotado o abandono (tono descendente) | | | |
| `nota.wav` | Escribir una nota con el lápiz | | | |
| `musica-facil.wav` | Música en bucle, nivel Fácil | | | |
| `musica-normal.wav` | Música en bucle, nivel Normal | | | |
| `musica-dificil.wav` | Música en bucle, nivel Difícil | | | |

Fuentes sugeridas con licencia CC0: https://kenney.nl/assets · https://freesound.org (filtrar por CC0). Si se usan archivos `.mp3` u `.ogg`, cambiar la extensión en `EFECTOS`/`musica` de `juego/views.py`.

## Tipografías

| Recurso | Autor | Fuente | Licencia |
|---|---|---|---|
| Shippori Mincho B1 | FONTDASU | Google Fonts | SIL Open Font License 1.1 |
| Zen Kaku Gothic New | Yoshimichi Ohira | Google Fonts | SIL Open Font License 1.1 |

## Iconos

Los iconos de la barra de herramientas (lápiz, borrador, deshacer, bombilla, altavoz, bandera) son SVG en línea con trazos al estilo de **Lucide** (https://lucide.dev), licencia ISC.

## Código

Todo el código de este repositorio fue escrito por el grupo con apoyo de asistentes de IA, como se declara en `docs/bitacora-ia.md`.
