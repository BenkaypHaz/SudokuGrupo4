"""Reglas de la partida. El navegador propone; aquí decide el servidor.

Todo lo que afecta el resultado (tiempo, validez de cada número, errores, pistas,
fin de la partida y puntaje) se calcula con datos del servidor.
"""
import secrets
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import IntegrityError, transaction
from django.db.models import F, Max
from django.shortcuts import get_object_or_404
from django.utils import timezone

from . import sudoku
from .models import EstadoPartida, Movimiento, Partida, PlantillaSudoku
from .niveles import (
    COSTO_ERROR,
    GRACIA_SEGUNDOS,
    PUNTAJE_BASE,
    PUNTAJE_MINIMO_VICTORIA,
    PUNTOS_POR_SEGUNDO,
    obtener_nivel,
)

EN_CURSO = EstadoPartida.EN_CURSO


class AccionInvalida(Exception):
    """Jugada mal formada o contra las reglas: responde 400 y no se aplica."""

    def __init__(self, codigo, mensaje):
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje


class HayPartidaEnCurso(Exception):
    def __init__(self, partida):
        super().__init__("Ya hay una partida en curso")
        self.partida = partida


class SinPlantillas(Exception):
    pass


# --- Tiempo y puntaje ----------------------------------------------------------

def redondear(valor):
    """Entero más cercano (las mitades suben), como pide la ficha."""
    return int(Decimal(str(valor)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def segundos_transcurridos(partida, ahora=None):
    ahora = ahora or timezone.now()
    return max(0.0, (ahora - partida.inicio_servidor).total_seconds())


def segundos_restantes(partida, ahora=None):
    if not partida.en_curso:
        return 0.0
    return max(0.0, partida.limite_segundos - segundos_transcurridos(partida, ahora))


def esta_vencida(partida, ahora=None):
    """Vence cuando pasó el límite más el margen de gracia por latencia."""
    return (
        partida.en_curso
        and segundos_transcurridos(partida, ahora) > partida.limite_segundos + GRACIA_SEGUNDOS
    )


def calcular_puntaje(nivel, segundos_restantes, errores, pistas):
    """(1200 + 1·segundos restantes − 100·errores − 100·pistas) × multiplicador.

    Mínimo 100 × multiplicador si gana. Devuelve (puntaje, detalle_del_calculo).
    """
    restantes = redondear(segundos_restantes)
    subtotal = (
        PUNTAJE_BASE
        + PUNTOS_POR_SEGUNDO * restantes
        - COSTO_ERROR * errores
        - nivel.costo_pista * pistas
    )
    minimo = redondear(PUNTAJE_MINIMO_VICTORIA * nivel.multiplicador)
    total = max(redondear(subtotal * nivel.multiplicador), minimo)
    detalle = {
        "base": PUNTAJE_BASE,
        "segundos_restantes": restantes,
        "errores": errores,
        "descuento_errores": COSTO_ERROR * errores,
        "pistas": pistas,
        "descuento_pistas": nivel.costo_pista * pistas,
        "subtotal": subtotal,
        "multiplicador": str(nivel.multiplicador),
        "minimo": minimo,
        "total": total,
    }
    return total, detalle


def _finalizar(partida, estado, ahora):
    """Única transición posible desde EN_CURSO; el puntaje se guarda una sola vez.

    El UPDATE condicionado a estado=EN_CURSO hace que un segundo cierre no cambie nada.
    """
    if estado == EstadoPartida.TIEMPO_AGOTADO:
        fin = partida.inicio_servidor + timedelta(seconds=partida.limite_segundos)
        duracion = partida.limite_segundos
    else:
        fin = ahora
        duracion = redondear(segundos_transcurridos(partida, ahora))

    puntaje = 0
    if estado == EstadoPartida.GANADA:
        nivel = obtener_nivel(partida.dificultad)
        restantes = max(0, partida.limite_segundos - duracion)
        puntaje, detalle = calcular_puntaje(
            nivel, restantes, partida.errores, partida.estado_juego.get("pistas", 0)
        )
        partida.estado_juego["puntaje_detalle"] = detalle

    actualizadas = Partida.objects.filter(pk=partida.pk, estado=EN_CURSO).update(
        estado=estado,
        fin_servidor=fin,
        duracion_segundos=duracion,
        puntaje=puntaje,
        estado_juego=partida.estado_juego,
    )
    if actualizadas:
        partida.estado = estado
        partida.fin_servidor = fin
        partida.duracion_segundos = duracion
        partida.puntaje = puntaje
    return bool(actualizadas)


def cerrar_si_vencida(partida, ahora=None):
    ahora = ahora or timezone.now()
    if esta_vencida(partida, ahora):
        return _finalizar(partida, EstadoPartida.TIEMPO_AGOTADO, ahora)
    return False


def cerrar_partidas_vencidas(usuario=None, ahora=None):
    """Cierre perezoso: marca TIEMPO_AGOTADO las partidas EN_CURSO cuyo límite pasó."""
    ahora = ahora or timezone.now()
    en_curso = Partida.objects.filter(estado=EN_CURSO)
    if usuario is not None:
        en_curso = en_curso.filter(usuario=usuario)
    cerradas = 0
    # order_by() vacío: el orden por defecto rompería el DISTINCT.
    for limite in en_curso.order_by().values_list("limite_segundos", flat=True).distinct():
        corte = ahora - timedelta(seconds=limite + GRACIA_SEGUNDOS)
        cerradas += en_curso.filter(limite_segundos=limite, inicio_servidor__lt=corte).update(
            estado=EstadoPartida.TIEMPO_AGOTADO,
            fin_servidor=F("inicio_servidor") + timedelta(seconds=limite),
            duracion_segundos=limite,
            puntaje=0,
        )
    return cerradas


# --- Estado de la partida -------------------------------------------------------

def solucion_de(partida):
    """Solución de la partida: la de la plantilla con la permutación de dígitos aplicada."""
    plantilla = PlantillaSudoku.objects.only("solucion", "tamano").get(
        pk=partida.estado_juego["plantilla_id"]
    )
    permutacion = sudoku.permutacion_digitos(partida.semilla, plantilla.tamano)
    return sudoku.aplicar_permutacion(plantilla.solucion, permutacion)


def siguiente_numero(partida):
    ultimo = partida.jugadas.aggregate(ultimo=Max("numero"))["ultimo"] or 0
    return ultimo + 1


def estado_publico(partida, ahora=None, siguiente=None):
    """Lo que el navegador puede ver. La solución solo se incluye al terminar."""
    nivel = obtener_nivel(partida.dificultad)
    juego = partida.estado_juego
    tamano = nivel.tamano
    datos = {
        "id": str(partida.pk),
        "estado": partida.estado,
        "estado_texto": partida.get_estado_display(),
        "finalizada": not partida.en_curso,
        "nivel": nivel.como_dict(),
        "tablero": sudoku.deserializar(juego["tablero_actual"], tamano),
        "iniciales": [
            [1 if ch != "0" else 0 for ch in juego["tablero_inicial"][f * tamano:(f + 1) * tamano]]
            for f in range(tamano)
        ],
        "reveladas": juego.get("reveladas", []),
        "errores": partida.errores,
        "pistas_usadas": juego.get("pistas", 0),
        "movimientos": partida.movimientos,
        "segundos_restantes": round(segundos_restantes(partida, ahora), 1),
        "siguiente_numero": siguiente if siguiente is not None else siguiente_numero(partida),
        "url_resultado": partida.get_resultado_url(),
    }
    if not partida.en_curso:
        datos["puntaje"] = partida.puntaje
        datos["duracion_segundos"] = partida.duracion_segundos
        datos["solucion"] = sudoku.deserializar(solucion_de(partida), tamano)
    return datos


# --- Casos de uso ---------------------------------------------------------------

def crear_partida(usuario, clave_nivel, confirmar_abandono=False):
    """Crea la partida del nivel elegido. Solo puede haber una EN_CURSO por usuario."""
    nivel = obtener_nivel(clave_nivel)
    ahora = timezone.now()
    with transaction.atomic():
        actual = Partida.objects.select_for_update().filter(usuario=usuario, estado=EN_CURSO).first()
        if actual and not cerrar_si_vencida(actual, ahora):
            if not confirmar_abandono:
                raise HayPartidaEnCurso(actual)
            _finalizar(actual, EstadoPartida.ABANDONADA, ahora)

        ids = list(PlantillaSudoku.objects.filter(dificultad=nivel.clave).values_list("id", flat=True))
        if not ids:
            raise SinPlantillas(
                f"No hay tableros de nivel {nivel.nombre}. Ejecute: python manage.py generar_sudokus"
            )
        plantilla = PlantillaSudoku.objects.get(pk=secrets.choice(ids))
        semilla = secrets.randbits(31)
        inicial = sudoku.aplicar_permutacion(
            plantilla.tablero_inicial, sudoku.permutacion_digitos(semilla, nivel.tamano)
        )
        try:
            with transaction.atomic():
                return Partida.objects.create(
                    usuario=usuario,
                    dificultad=nivel.clave,
                    inicio_servidor=ahora,
                    limite_segundos=nivel.limite_segundos,
                    semilla=semilla,
                    estado_juego={
                        "plantilla_id": plantilla.pk,
                        "tablero_inicial": inicial,
                        "tablero_actual": inicial,
                        "pistas": 0,
                        "reveladas": [],
                    },
                )
        except IntegrityError:
            # Otra petición simultánea creó la partida primero (restricción única).
            raise HayPartidaEnCurso(
                Partida.objects.filter(usuario=usuario, estado=EN_CURSO).first()
            ) from None


def consultar_estado(usuario, partida_id):
    with transaction.atomic():
        partida = get_object_or_404(Partida.objects.select_for_update(), pk=partida_id, usuario=usuario)
        ahora = timezone.now()
        cerrar_si_vencida(partida, ahora)
        return estado_publico(partida, ahora)


def abandonar(usuario, partida_id):
    """Devuelve (codigo_http, cuerpo). Repetir el abandono no cambia nada (409)."""
    with transaction.atomic():
        partida = get_object_or_404(Partida.objects.select_for_update(), pk=partida_id, usuario=usuario)
        ahora = timezone.now()
        cerrar_si_vencida(partida, ahora)
        if not partida.en_curso:
            return 409, {"error": "partida_finalizada", "mensaje": "La partida ya terminó.",
                         "partida": estado_publico(partida, ahora)}
        _finalizar(partida, EstadoPartida.ABANDONADA, ahora)
        return 200, {"partida": estado_publico(partida, ahora)}


def _entero(valor):
    # bool es subclase de int: se rechaza para no aceptar true/false como números.
    if isinstance(valor, bool):
        return None
    if isinstance(valor, int):
        return valor
    if isinstance(valor, str) and valor.strip().lstrip("-").isdigit():
        return int(valor)
    return None


def _leer_solicitud(datos):
    if not isinstance(datos, dict):
        raise AccionInvalida("json_invalido", "Se esperaba un objeto JSON.")
    numero = _entero(datos.get("numero"))
    if numero is None or numero < 1:
        raise AccionInvalida("numero_invalido", "Falta el número de secuencia de la jugada.")
    tipo = datos.get("tipo")
    if tipo not in Movimiento.Tipo.values:
        raise AccionInvalida("tipo_invalido", "La acción debe ser 'numero' o 'pista'.")
    f, c = _entero(datos.get("f")), _entero(datos.get("c"))
    if f is None or c is None:
        raise AccionInvalida("casilla_invalida", "Faltan la fila y la columna.")
    valor = None
    if tipo == Movimiento.Tipo.NUMERO:
        valor = _entero(datos.get("valor"))
        if valor is None:
            raise AccionInvalida("valor_invalido", "Falta el valor.")
    return numero, tipo, f, c, valor


def _misma_solicitud(movimiento, tipo, f, c, valor):
    previo = movimiento.datos
    if movimiento.tipo != tipo or previo.get("f") != f or previo.get("c") != c:
        return False
    return tipo == Movimiento.Tipo.PISTA or previo.get("valor") == valor


def procesar_accion(usuario, partida_id, datos):
    """Valida y aplica una jugada. Devuelve (codigo_http, cuerpo).

    Orden de comprobaciones: duplicado → fin de partida (409) → secuencia → reglas (400).
    """
    numero, tipo, f, c, valor = _leer_solicitud(datos)

    with transaction.atomic():
        # El bloqueo de fila serializa las jugadas simultáneas de una misma partida.
        partida = get_object_or_404(Partida.objects.select_for_update(), pk=partida_id, usuario=usuario)
        ahora = timezone.now()

        previa = partida.jugadas.filter(numero=numero).first()
        if previa:
            if _misma_solicitud(previa, tipo, f, c, valor):
                return 200, {**previa.respuesta, "duplicada": True}
            return 409, {"error": "secuencia_usada",
                         "mensaje": "Ese número de jugada ya se usó para otra acción.",
                         "partida": estado_publico(partida, ahora)}

        cerrar_si_vencida(partida, ahora)
        if not partida.en_curso:
            return 409, {"error": "partida_finalizada", "mensaje": "La partida ya terminó.",
                         "partida": estado_publico(partida, ahora)}

        esperado = siguiente_numero(partida)
        if numero != esperado:
            return 409, {"error": "secuencia_fuera_de_orden",
                         "mensaje": f"Se esperaba la jugada número {esperado}.",
                         "partida": estado_publico(partida, ahora, esperado)}

        nivel = obtener_nivel(partida.dificultad)
        tamano = nivel.tamano
        if not (0 <= f < tamano and 0 <= c < tamano):
            raise AccionInvalida("fuera_de_rango", f"La casilla debe estar entre 0 y {tamano - 1}.")
        if valor is not None and not 1 <= valor <= tamano:
            raise AccionInvalida("fuera_de_rango", f"El número debe estar entre 1 y {tamano}.")

        juego = partida.estado_juego
        if juego["tablero_inicial"][f * tamano + c] != "0":
            raise AccionInvalida("casilla_inicial", "Las casillas iniciales no se pueden modificar.")
        tablero = sudoku.deserializar(juego["tablero_actual"], tamano)
        if tablero[f][c]:
            raise AccionInvalida("casilla_resuelta", "Esa casilla ya está resuelta.")
        if tipo == Movimiento.Tipo.PISTA and juego.get("pistas", 0) >= nivel.pistas_ayuda:
            raise AccionInvalida("sin_pistas", "No quedan pistas de ayuda en este nivel.")

        solucion = sudoku.deserializar(solucion_de(partida), tamano)
        respuesta = {"numero": numero, "tipo": tipo, "f": f, "c": c, "conflictos": [], "zonas_completadas": []}
        if tipo == Movimiento.Tipo.PISTA:
            valor = solucion[f][c]
            correcto = True
            juego["pistas"] = juego.get("pistas", 0) + 1
            juego.setdefault("reveladas", []).append([f, c])
            respuesta["resultado"] = "pista"
        else:
            correcto = solucion[f][c] == valor
            if correcto:
                respuesta["resultado"] = "correcto"
            else:
                partida.errores += 1
                respuesta["resultado"] = "incorrecto"
                if nivel.resaltar_conflictos:
                    respuesta["conflictos"] = sudoku.conflictos(tablero, f, c, valor)
        respuesta["valor"] = valor

        if correcto:
            tablero[f][c] = valor
            respuesta["zonas_completadas"] = sudoku.zonas_completas(tablero, f, c)
        juego["tablero_actual"] = sudoku.serializar(tablero)
        partida.movimientos += 1
        partida.estado_juego = juego
        partida.save(update_fields=["errores", "movimientos", "estado_juego"])

        if partida.errores > nivel.errores_permitidos:
            _finalizar(partida, EstadoPartida.PERDIDA, ahora)
        elif all(all(fila) for fila in tablero):
            _finalizar(partida, EstadoPartida.GANADA, ahora)
        elif segundos_transcurridos(partida, ahora) > partida.limite_segundos:
            # Jugada aceptada dentro del margen de gracia, pero el tiempo ya terminó.
            _finalizar(partida, EstadoPartida.TIEMPO_AGOTADO, ahora)

        respuesta["partida"] = estado_publico(partida, ahora, numero + 1)
        Movimiento.objects.create(
            partida=partida,
            numero=numero,
            tipo=tipo,
            datos={"f": f, "c": c, "valor": valor, "correcto": correcto},
            respuesta=respuesta,
            aceptado=correcto,
        )
        return 200, respuesta
