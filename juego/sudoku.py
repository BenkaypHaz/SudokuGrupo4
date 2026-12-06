"""Algoritmos de Sudoku sin dependencias de Django.

Un tablero es una lista de filas con enteros; 0 representa una casilla vacía.
En la base de datos se guarda serializado como cadena de dígitos fila por fila.

- generar_solucion: backtracking que llena la cuadrícula probando números en orden aleatorio.
- contar_soluciones: solucionador que se detiene al encontrar `limite` soluciones (2 basta
  para saber si la solución es única).
- excavar: quita casillas una a una y devuelve la casilla si deja de haber solución única.
"""
import hashlib
import random

# Tamaño de cuadrícula -> (filas, columnas) de cada bloque.
BLOQUES = {4: (2, 2), 6: (2, 3), 9: (3, 3)}


def dimensiones_bloque(tamano):
    try:
        return BLOQUES[tamano]
    except KeyError:
        raise ValueError(f"Tamaño de cuadrícula no soportado: {tamano}") from None


def indice_bloque(f, c, tamano):
    filas_bloque, cols_bloque = dimensiones_bloque(tamano)
    return (f // filas_bloque) * (tamano // cols_bloque) + c // cols_bloque


def casillas_del_bloque(indice, tamano):
    filas_bloque, cols_bloque = dimensiones_bloque(tamano)
    bloques_por_fila = tamano // cols_bloque
    f0 = (indice // bloques_por_fila) * filas_bloque
    c0 = (indice % bloques_por_fila) * cols_bloque
    return [(f, c) for f in range(f0, f0 + filas_bloque) for c in range(c0, c0 + cols_bloque)]


# --- Serialización -------------------------------------------------------------

def serializar(tablero):
    return "".join(str(v) for fila in tablero for v in fila)


def deserializar(cadena, tamano):
    if len(cadena) != tamano * tamano:
        raise ValueError("La cadena no corresponde al tamaño del tablero")
    return [[int(cadena[f * tamano + c]) for c in range(tamano)] for f in range(tamano)]


def huella(tamano, tablero_inicial):
    """Hash del tablero inicial; evita plantillas duplicadas (restricción única)."""
    return hashlib.sha256(f"{tamano}:{tablero_inicial}".encode()).hexdigest()


def permutacion_digitos(semilla, tamano):
    """Permutación determinista de 1..n a partir de la semilla de la partida."""
    digitos = list(range(1, tamano + 1))
    random.Random(semilla).shuffle(digitos)
    return {i + 1: d for i, d in enumerate(digitos)}


def aplicar_permutacion(cadena, permutacion):
    """Renombra los dígitos (0 se conserva). El tablero sigue siendo válido y de solución única."""
    return "".join(str(permutacion[int(ch)]) if ch != "0" else "0" for ch in cadena)


# --- Solucionador --------------------------------------------------------------

def _resolver(tablero, limite, rng=None):
    """Busca hasta `limite` soluciones con retroceso y heurística de mínimos candidatos.

    Devuelve (soluciones_encontradas, primera_solucion). Si `rng` existe, los
    candidatos se prueban en orden aleatorio (sirve para generar tableros llenos).
    """
    tamano = len(tablero)
    completo = ((1 << tamano) - 1) << 1  # bits 1..n encendidos
    filas, cols, bloques = [0] * tamano, [0] * tamano, [0] * tamano
    rejilla = [fila[:] for fila in tablero]
    vacias = []
    for f in range(tamano):
        for c in range(tamano):
            b = indice_bloque(f, c, tamano)
            valor = rejilla[f][c]
            if valor:
                bit = 1 << valor
                if (filas[f] | cols[c] | bloques[b]) & bit:
                    return 0, None  # el tablero ya repite un número
                filas[f] |= bit
                cols[c] |= bit
                bloques[b] |= bit
            else:
                vacias.append((f, c, b))

    encontradas = 0
    primera = None

    def buscar(pendientes):
        nonlocal encontradas, primera
        if not pendientes:
            encontradas += 1
            if primera is None:
                primera = [fila[:] for fila in rejilla]
            return encontradas >= limite

        # Elegir la casilla con menos candidatos reduce mucho el árbol de búsqueda.
        mejor, mejor_mascara, mejor_cuenta = 0, 0, tamano + 1
        for i, (f, c, b) in enumerate(pendientes):
            mascara = completo & ~(filas[f] | cols[c] | bloques[b])
            cuenta = mascara.bit_count()
            if cuenta < mejor_cuenta:
                mejor, mejor_mascara, mejor_cuenta = i, mascara, cuenta
                if cuenta <= 1:
                    break
        if mejor_cuenta == 0:
            return False

        f, c, b = pendientes[mejor]
        resto = pendientes[:mejor] + pendientes[mejor + 1:]
        candidatos = [1 << v for v in range(1, tamano + 1) if mejor_mascara & (1 << v)]
        if rng is not None:
            rng.shuffle(candidatos)
        for bit in candidatos:
            rejilla[f][c] = bit.bit_length() - 1
            filas[f] |= bit
            cols[c] |= bit
            bloques[b] |= bit
            parar = buscar(resto)
            filas[f] ^= bit
            cols[c] ^= bit
            bloques[b] ^= bit
            if parar:
                rejilla[f][c] = 0
                return True
        rejilla[f][c] = 0
        return False

    buscar(vacias)
    return encontradas, primera


def contar_soluciones(tablero, limite=2):
    return _resolver(tablero, limite)[0]


def resolver(tablero):
    return _resolver(tablero, 1)[1]


def generar_solucion(tamano, rng):
    vacio = [[0] * tamano for _ in range(tamano)]
    return _resolver(vacio, 1, rng)[1]


def excavar(solucion, pistas_objetivo, rng):
    """Quita casillas en orden aleatorio conservando la solución única.

    Una casilla que no se pudo quitar nunca se podrá quitar después (quitar más
    casillas solo aumenta las soluciones), por eso basta una pasada.
    Devuelve (tablero_inicial, pistas_restantes).
    """
    tamano = len(solucion)
    tablero = [fila[:] for fila in solucion]
    posiciones = [(f, c) for f in range(tamano) for c in range(tamano)]
    rng.shuffle(posiciones)
    pistas = tamano * tamano
    for f, c in posiciones:
        if pistas <= pistas_objetivo:
            break
        valor = tablero[f][c]
        tablero[f][c] = 0
        if contar_soluciones(tablero, 2) == 1:
            pistas -= 1
        else:
            tablero[f][c] = valor
    return tablero, pistas


def generar_sudoku(tamano, pistas_objetivo, rng=None, max_intentos=200):
    """Genera (tablero_inicial, solucion) con exactamente `pistas_objetivo` casillas iniciales."""
    rng = rng or random.Random()
    for intento in range(1, max_intentos + 1):
        solucion = generar_solucion(tamano, rng)
        inicial, pistas = excavar(solucion, pistas_objetivo, rng)
        if pistas == pistas_objetivo:
            return inicial, solucion, intento
    raise RuntimeError(
        f"No se logró un tablero {tamano}x{tamano} de {pistas_objetivo} pistas en {max_intentos} intentos"
    )


# --- Validaciones y ayudas para el juego --------------------------------------

def es_solucion_valida(tablero):
    """Cada fila, columna y bloque contiene 1..n exactamente una vez."""
    tamano = len(tablero)
    esperado = set(range(1, tamano + 1))
    for i in range(tamano):
        if set(tablero[i]) != esperado:
            return False
        if {tablero[f][i] for f in range(tamano)} != esperado:
            return False
        if {tablero[f][c] for f, c in casillas_del_bloque(i, tamano)} != esperado:
            return False
    return True


def conflictos(tablero, f, c, valor):
    """Casillas de la fila, columna o bloque de (f, c) que ya contienen `valor`."""
    tamano = len(tablero)
    vecinas = {(f, j) for j in range(tamano)} | {(i, c) for i in range(tamano)}
    vecinas |= set(casillas_del_bloque(indice_bloque(f, c, tamano), tamano))
    vecinas.discard((f, c))
    return sorted([i, j] for i, j in vecinas if tablero[i][j] == valor)


def zonas_completas(tablero, f, c):
    """Fila, columna y bloque de (f, c) que quedaron llenos."""
    tamano = len(tablero)
    zonas = []
    if all(tablero[f][j] for j in range(tamano)):
        zonas.append({"tipo": "fila", "indice": f})
    if all(tablero[i][c] for i in range(tamano)):
        zonas.append({"tipo": "columna", "indice": c})
    b = indice_bloque(f, c, tamano)
    if all(tablero[i][j] for i, j in casillas_del_bloque(b, tamano)):
        zonas.append({"tipo": "bloque", "indice": b})
    return zonas
