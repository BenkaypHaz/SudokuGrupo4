"""Historial, estadísticas y clasificación: se construyen con consultas, no se guardan aparte."""
from django.db.models import Avg, Count, F, Max, Min, Q, Window
from django.db.models.functions import RowNumber

from .models import EstadoPartida, Partida
from .niveles import NIVELES

GANADA = EstadoPartida.GANADA


def clasificacion(clave_nivel, limite=10):
    """Los mejores puntajes de partidas ganadas: un registro por usuario (su mejor
    resultado), con desempate por menor duración y luego por fecha."""
    orden = [F("puntaje").desc(), F("duracion_segundos").asc(), F("fin_servidor").asc()]
    return (
        Partida.objects.filter(dificultad=clave_nivel, estado=GANADA)
        .annotate(posicion_usuario=Window(RowNumber(), partition_by=[F("usuario_id")], order_by=orden))
        .filter(posicion_usuario=1)
        .select_related("usuario", "usuario__perfil")
        .order_by(*orden)[:limite]
    )


def estadisticas_usuario(usuario):
    """Totales y desglose por nivel de las partidas terminadas del usuario.

    Abandonos y tiempo agotado cuentan como derrotas.
    """
    terminadas = Partida.objects.filter(usuario=usuario).exclude(estado=EstadoPartida.EN_CURSO)
    agregados = {
        "jugadas": Count("id"),
        "ganadas": Count("id", filter=Q(estado=GANADA)),
        "mejor_puntaje": Max("puntaje", filter=Q(estado=GANADA)),
        "mejor_tiempo": Min("duracion_segundos", filter=Q(estado=GANADA)),
        "tiempo_promedio": Avg("duracion_segundos", filter=Q(estado=GANADA)),
    }
    totales = _completar(terminadas.aggregate(**agregados))
    por_nivel_db = {
        fila["dificultad"]: fila
        for fila in terminadas.values("dificultad").order_by().annotate(**agregados)
    }
    por_nivel = []
    for clave, nivel in NIVELES.items():
        fila = _completar(por_nivel_db.get(clave, {}))
        fila["nivel"] = nivel
        promedio = fila["tiempo_promedio"]
        fila["segundos_por_casilla"] = (
            round(promedio / nivel.casillas_por_completar, 1) if promedio else None
        )
        por_nivel.append(fila)
    return {"totales": totales, "por_nivel": por_nivel}


def _completar(fila):
    jugadas = fila.get("jugadas") or 0
    ganadas = fila.get("ganadas") or 0
    promedio = fila.get("tiempo_promedio")
    return {
        "jugadas": jugadas,
        "ganadas": ganadas,
        "perdidas": jugadas - ganadas,
        "porcentaje_victorias": round(100 * ganadas / jugadas, 1) if jugadas else 0,
        "mejor_puntaje": fila.get("mejor_puntaje"),
        "mejor_tiempo": fila.get("mejor_tiempo"),
        "tiempo_promedio": round(promedio) if promedio is not None else None,
    }
