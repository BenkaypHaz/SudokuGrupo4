import json
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import connection
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from cuentas.models import PerfilJugador

from . import servicios
from .consultas import clasificacion as consultar_clasificacion
from .models import EstadoPartida, Partida
from .niveles import NIVELES, obtener_nivel

# Efectos de sonido de la partida (archivos en juego/static/juego/audio/).
EFECTOS = ("correcto", "error", "arpegio", "pista", "tic", "victoria", "derrota", "nota")


def _partida_en_curso(usuario):
    if not usuario.is_authenticated:
        return None
    servicios.cerrar_partidas_vencidas(usuario=usuario)
    return Partida.objects.filter(usuario=usuario, estado=EstadoPartida.EN_CURSO).first()


# --- Páginas ---------------------------------------------------------------------

def inicio(request):
    # Tablero decorativo 6 × 6: "." vacía, "*" antecede a un número del jugador.
    patron = "1*2.4*56 4.6*12. *23.56*4 5.4*2.1 3*1.6*45 .45*3*12"
    casillas, jugador = [], False
    for ch in patron.replace(" ", ""):
        if ch == "*":
            jugador = True
            continue
        casillas.append({"valor": "" if ch == "." else ch, "jugador": jugador, "retraso": len(casillas) * 45})
        jugador = False
    return render(request, "juego/inicio.html", {
        "partida_en_curso": _partida_en_curso(request.user),
        "mini_tablero": casillas,
        "niveles": NIVELES.values(),
    })


def instrucciones(request):
    # Ejemplo ilustrado: un 6 × 6 resuelto con algunas casillas vacías.
    ejemplo = [
        [1, 2, 3, 4, 5, 6],
        [4, 5, 6, 1, 2, 3],
        [2, 3, 1, 5, 6, 4],
        [5, 6, 4, 2, 3, 1],
        [3, 1, 2, 6, 4, 5],
        [6, 4, 5, 3, 1, 2],
    ]
    vacias = {(0, 2), (1, 4), (2, 0), (2, 5), (3, 3), (4, 1), (5, 4), (5, 0)}
    filas = [
        [{"valor": "" if (f, c) in vacias else v, "objetivo": (f, c) == (0, 2)} for c, v in enumerate(fila)]
        for f, fila in enumerate(ejemplo)
    ]
    return render(request, "juego/instrucciones.html", {"ejemplo": filas, "niveles": NIVELES.values()})


@login_required
def jugar(request):
    return render(request, "juego/jugar.html", {
        "niveles": NIVELES.values(),
        "partida_en_curso": _partida_en_curso(request.user),
    })


@login_required
@require_POST
def nueva_partida(request):
    clave = request.POST.get("dificultad", "")
    if clave not in NIVELES:
        messages.error(request, "Elija un nivel válido.")
        return redirect("juego:jugar")
    try:
        partida = servicios.crear_partida(
            request.user, clave, confirmar_abandono=request.POST.get("confirmar") == "1"
        )
    except servicios.HayPartidaEnCurso:
        messages.warning(request, "Tienes una partida en curso. Confirma si quieres abandonarla.")
        return redirect("juego:jugar")
    except servicios.SinPlantillas as error:
        messages.error(request, str(error))
        return redirect("juego:jugar")
    return redirect(partida)


@login_required
@never_cache
def partida(request, partida_id):
    partida = get_object_or_404(Partida, pk=partida_id, usuario=request.user)
    servicios.cerrar_si_vencida(partida)
    if not partida.en_curso:
        return redirect("juego:resultado", partida_id=partida.pk)
    perfil, _ = PerfilJugador.objects.get_or_create(user=request.user)
    nivel = obtener_nivel(partida.dificultad)
    config = {
        "partida_id": str(partida.pk),
        "nivel": nivel.como_dict(),
        "nueva": partida.movimientos == 0,
        "urls": {
            "estado": reverse("juego:api_estado", args=[partida.pk]),
            "accion": reverse("juego:api_accion", args=[partida.pk]),
            "abandonar": reverse("juego:api_abandonar", args=[partida.pk]),
            "audio": reverse("api_audio"),
            "login": reverse("cuentas:login"),
        },
        "audio": {
            "preferencias": perfil.preferencias_audio(),
            "efectos": {nombre: static(f"juego/audio/{nombre}.wav") for nombre in EFECTOS},
            "musica": static(f"juego/audio/musica-{nivel.clave}.wav"),
        },
    }
    return render(request, "juego/partida.html", {
        "partida": partida,
        "nivel": nivel,
        "config": config,
        "preferencias_audio": perfil.preferencias_audio(),
    })


@login_required
def resultado(request, partida_id):
    partida = get_object_or_404(Partida, pk=partida_id, usuario=request.user)
    servicios.cerrar_si_vencida(partida)
    if partida.en_curso:
        return redirect(partida)
    nivel = obtener_nivel(partida.dificultad)
    juego = partida.estado_juego
    actual = juego["tablero_actual"]
    solucion = servicios.solucion_de(partida)
    inicial = juego["tablero_inicial"]
    reveladas = {tuple(casilla) for casilla in juego.get("reveladas", [])}
    tamano = nivel.tamano
    filas_bloque, cols_bloque = nivel.bloque
    tablero = []
    for f in range(tamano):
        fila = []
        for c in range(tamano):
            i = f * tamano + c
            if inicial[i] != "0":
                tipo = "inicial"
            elif (f, c) in reveladas:
                tipo = "revelada"
            elif actual[i] != "0":
                tipo = "resuelta"
            else:
                tipo = "solucion"  # no la completó: se muestra en gris
            fila.append({
                "valor": solucion[i],
                "tipo": tipo,
                "borde_derecho": (c + 1) % cols_bloque == 0 and c + 1 < tamano,
                "borde_inferior": (f + 1) % filas_bloque == 0 and f + 1 < tamano,
            })
        tablero.append(fila)
    return render(request, "juego/resultado.html", {
        "partida": partida,
        "nivel": nivel,
        "tablero": tablero,
        "pistas": juego.get("pistas", 0),
        "detalle": juego.get("puntaje_detalle"),
        "completadas": sum(1 for f in range(tamano) for c in range(tamano)
                           if inicial[f * tamano + c] == "0" and actual[f * tamano + c] != "0"),
    })


@login_required
def historial(request):
    servicios.cerrar_partidas_vencidas(usuario=request.user)
    partidas = Partida.objects.filter(usuario=request.user).order_by("-inicio_servidor")
    pagina = Paginator(partidas, 10).get_page(request.GET.get("pagina"))
    return render(request, "juego/historial.html", {"pagina": pagina})


def clasificacion(request):
    clave = request.GET.get("nivel", "facil")
    if clave not in NIVELES:
        clave = "facil"
    servicios.cerrar_partidas_vencidas()
    return render(request, "juego/clasificacion.html", {
        "nivel": NIVELES[clave],
        "niveles": NIVELES.values(),
        "registros": consultar_clasificacion(clave),
    })


@require_GET
@never_cache
def salud(request):
    """200 si la aplicación y la base de datos responden; 503 si la base no responde."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception as error:  # noqa: BLE001 - cualquier fallo de la base es "no saludable"
        return JsonResponse({"estado": "error", "base_de_datos": str(error)[:200]}, status=503)
    return JsonResponse({"estado": "ok", "base_de_datos": "ok"})


# --- API JSON ----------------------------------------------------------------------

def _api_login_requerido(vista):
    """Como login_required, pero responde 401 en JSON en lugar de redirigir."""
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({"error": "no_autenticado", "mensaje": "Inicie sesión."}, status=401)
        return vista(request, *args, **kwargs)
    return envoltura


@require_GET
@never_cache
@_api_login_requerido
def api_estado(request, partida_id):
    return JsonResponse(servicios.consultar_estado(request.user, partida_id))


@require_POST
@_api_login_requerido
def api_accion(request, partida_id):
    try:
        datos = json.loads(request.body or b"")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "json_invalido", "mensaje": "El cuerpo no es JSON válido."}, status=400)
    try:
        codigo, cuerpo = servicios.procesar_accion(request.user, partida_id, datos)
    except servicios.AccionInvalida as error:
        return JsonResponse({"error": error.codigo, "mensaje": error.mensaje}, status=400)
    return JsonResponse(cuerpo, status=codigo)


@require_POST
@_api_login_requerido
def api_abandonar(request, partida_id):
    codigo, cuerpo = servicios.abandonar(request.user, partida_id)
    return JsonResponse(cuerpo, status=codigo)

