"""Versión de los archivos estáticos propios.

El proxy guarda en caché los estáticos 24 h; al agregar ?v=<huella> a la URL, el
navegador descarga de nuevo el CSS y el JS solo cuando su contenido cambia.
"""
import hashlib
from functools import lru_cache
from pathlib import Path

ARCHIVOS = ("css/app.css", "js/partida.js", "js/audio.js")
BASE = Path(__file__).resolve().parent / "static" / "juego"


@lru_cache(maxsize=1)
def _huella():
    h = hashlib.sha256()
    for nombre in ARCHIVOS:
        h.update((BASE / nombre).read_bytes())
    return h.hexdigest()[:10]


def version_estaticos(request):
    return {"VERSION_ESTATICOS": _huella()}
