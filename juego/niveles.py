"""Parámetros de cada nivel, tal como los define la ficha del Proyecto 4."""
from dataclasses import dataclass
from decimal import Decimal

from .sudoku import dimensiones_bloque


@dataclass(frozen=True)
class Nivel:
    clave: str
    nombre: str
    tamano: int                # casillas por lado
    casillas_iniciales: int    # pistas iniciales del tablero
    errores_permitidos: int    # se pierde al superar este número
    pistas_ayuda: int          # pistas que el jugador puede pedir
    costo_pista: int           # puntos que descuenta cada pista
    resaltar_conflictos: bool
    limite_segundos: int
    multiplicador: Decimal

    @property
    def casillas_totales(self):
        return self.tamano * self.tamano

    @property
    def casillas_por_completar(self):
        return self.casillas_totales - self.casillas_iniciales

    @property
    def bloque(self):
        return dimensiones_bloque(self.tamano)

    @property
    def minutos(self):
        return self.limite_segundos // 60

    def como_dict(self):
        filas_bloque, cols_bloque = self.bloque
        return {
            "clave": self.clave,
            "nombre": self.nombre,
            "tamano": self.tamano,
            "bloque": [filas_bloque, cols_bloque],
            "casillas_iniciales": self.casillas_iniciales,
            "errores_permitidos": self.errores_permitidos,
            "pistas_ayuda": self.pistas_ayuda,
            "costo_pista": self.costo_pista,
            "resaltar_conflictos": self.resaltar_conflictos,
            "limite_segundos": self.limite_segundos,
            "multiplicador": str(self.multiplicador),
        }


NIVELES = {
    "facil": Nivel(
        clave="facil", nombre="Fácil", tamano=6, casillas_iniciales=18,
        errores_permitidos=5, pistas_ayuda=2, costo_pista=100,
        resaltar_conflictos=True, limite_segundos=360, multiplicador=Decimal("1.0"),
    ),
    "normal": Nivel(
        clave="normal", nombre="Normal", tamano=9, casillas_iniciales=36,
        errores_permitidos=4, pistas_ayuda=1, costo_pista=100,
        resaltar_conflictos=True, limite_segundos=900, multiplicador=Decimal("1.5"),
    ),
    "dificil": Nivel(
        clave="dificil", nombre="Difícil", tamano=9, casillas_iniciales=28,
        errores_permitidos=3, pistas_ayuda=0, costo_pista=100,
        resaltar_conflictos=False, limite_segundos=1200, multiplicador=Decimal("2.0"),
    ),
}

# Base de la fórmula: (1200 + segundos restantes − 100·errores − 100·pistas) × multiplicador
PUNTAJE_BASE = 1200
PUNTOS_POR_SEGUNDO = 1
COSTO_ERROR = 100
PUNTAJE_MINIMO_VICTORIA = 100

# Se aceptan jugadas que lleguen hasta 2 s después del límite (latencia de red).
GRACIA_SEGUNDOS = 2


def obtener_nivel(clave):
    return NIVELES[clave]
