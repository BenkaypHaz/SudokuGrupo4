"""Genera los 11 archivos de audio del juego por síntesis (sin muestras externas).

Uso:  python scripts/generar_audio.py
Salida: juego/static/juego/audio/*.wav (mono, 22 050 Hz, 16 bits).

Todo el sonido se calcula aquí con senos, ondas triangulares y ruido, así que es
obra propia del grupo y no depende de licencias de terceros. La semilla fija hace
que el resultado sea siempre el mismo.
"""
import math
import random
import struct
import wave
from pathlib import Path

TASA = 22050
DESTINO = Path(__file__).resolve().parent.parent / "juego" / "static" / "juego" / "audio"
TAU = 2 * math.pi


def frecuencia(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def lienzo(segundos):
    return [0.0] * int(segundos * TASA)


def sumar(buf, inicio, muestras, circular=False):
    i0 = int(inicio * TASA)
    n = len(buf)
    for k, v in enumerate(muestras):
        j = i0 + k
        if j >= n:
            if not circular:
                break
            j %= n
        buf[j] += v


def pulso(f, dur, vol=0.5, armonicos=(1.0, 0.35, 0.12), ataque=0.004, caida=4.0, deslizar=0.0):
    """Nota pulsada (tipo koto o campana) con decaimiento exponencial."""
    n = int(dur * TASA)
    salida = []
    fase = [0.0] * len(armonicos)
    for i in range(n):
        t = i / TASA
        fi = f * (1 + deslizar * t / dur)
        env = min(1.0, t / ataque) * math.exp(-caida * t)
        v = 0.0
        for h, a in enumerate(armonicos):
            fase[h] += TAU * fi * (h + 1) / TASA
            v += a * math.sin(fase[h])
        salida.append(vol * env * v)
    # fundido final para evitar clics
    m = min(200, n)
    for i in range(m):
        salida[n - m + i] *= (m - i) / m
    return salida


def triangular(f, dur, vol=0.3, ataque=0.02, liberar=0.1, deslizar=0.0):
    n = int(dur * TASA)
    salida = []
    fase = 0.0
    for i in range(n):
        t = i / TASA
        fi = f * (1 + deslizar * t / dur)
        fase = (fase + fi / TASA) % 1.0
        onda = 4 * abs(fase - 0.5) - 1
        env = min(1.0, t / ataque, (dur - t) / liberar if liberar else 1.0)
        salida.append(vol * max(env, 0.0) * onda)
    return salida


def ruido(dur, vol=0.3, caida=60.0, suavizado=0.5, semilla=1):
    rnd = random.Random(semilla)
    n = int(dur * TASA)
    salida, previo = [], 0.0
    for i in range(n):
        t = i / TASA
        previo = suavizado * previo + (1 - suavizado) * rnd.uniform(-1, 1)
        salida.append(vol * previo * math.exp(-caida * t))
    return salida


def guardar(nombre, buf, pico=0.85):
    maximo = max(1e-9, max(abs(v) for v in buf))
    escala = pico / maximo
    DESTINO.mkdir(parents=True, exist_ok=True)
    with wave.open(str(DESTINO / f"{nombre}.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TASA)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, v * escala)) * 32767)) for v in buf))
    print(f"{nombre}.wav  {len(buf) / TASA:.2f} s")


# ---------------------------------------------------------------- efectos

def efectos():
    b = lienzo(0.25)
    sumar(b, 0, pulso(frecuencia(84), 0.25, caida=18))          # Do6 breve
    guardar("correcto", b, 0.6)

    b = lienzo(0.32)
    sumar(b, 0, triangular(frecuencia(43), 0.3, vol=0.5, liberar=0.08, deslizar=-0.25))
    sumar(b, 0, triangular(frecuencia(44), 0.3, vol=0.3, liberar=0.08, deslizar=-0.25))  # leve disonancia
    guardar("error", b, 0.6)

    b = lienzo(0.75)
    for k, m in enumerate((72, 76, 79, 84)):                     # Do Mi Sol Do
        sumar(b, k * 0.075, pulso(frecuencia(m), 0.5, caida=7))
    guardar("arpegio", b, 0.65)

    b = lienzo(0.9)
    for k, m in enumerate((88, 91, 93, 96, 100)):                # destellos agudos ascendentes
        sumar(b, k * 0.06, pulso(frecuencia(m), 0.6, vol=0.35, armonicos=(1.0, 0.0, 0.25), caida=6))
    sumar(b, 0, ruido(0.6, vol=0.08, caida=6, suavizado=0.1, semilla=7))
    guardar("pista", b, 0.55)

    b = lienzo(0.08)
    sumar(b, 0, pulso(1800, 0.06, armonicos=(1.0, 0.5), caida=70))
    sumar(b, 0, ruido(0.03, vol=0.4, caida=200, semilla=3))
    guardar("tic", b, 0.55)

    b = lienzo(1.8)
    for k, m in enumerate((72, 76, 79)):
        sumar(b, k * 0.13, pulso(frecuencia(m), 0.4, caida=6))
    for m in (72, 76, 79, 84):                                   # acorde final sostenido
        sumar(b, 0.42, pulso(frecuencia(m), 1.35, vol=0.3, caida=2.2))
    sumar(b, 0.42, triangular(frecuencia(48), 1.3, vol=0.25, liberar=0.5))
    guardar("victoria", b, 0.75)

    b = lienzo(1.7)
    for k, m in enumerate((67, 66, 65, 64)):                     # Sol Fa# Fa Mi descendente
        dur = 0.35 if k < 3 else 0.8
        sumar(b, k * 0.3, triangular(frecuencia(m - 12), dur, vol=0.35, liberar=0.12 if k < 3 else 0.6))
    guardar("derrota", b, 0.6)

    b = lienzo(0.1)
    sumar(b, 0, ruido(0.09, vol=0.5, caida=30, suavizado=0.2, semilla=5))
    guardar("nota", b, 0.35)


# ---------------------------------------------------------------- música en bucle

def musica(nombre, escala, raiz, bpm, compases, caida, bajo_cada, semilla, pulso_bajo=False):
    """Melodía pentatónica pulsada sobre un bajo suave. Dura un número exacto de
    tiempos y las colas se suman al inicio, para que el bucle no tenga corte."""
    rnd = random.Random(semilla)
    tiempo = 60 / bpm
    total = compases * 4
    buf = lienzo(total * tiempo)
    notas = [raiz + 12 + o for o in escala] + [raiz + 24 + o for o in escala[:3]]
    idx = 2
    t = 0.0
    while t < total - 0.01:
        paso = rnd.choice((0.5, 0.5, 1.0, 1.0, 1.5)) if t % 4 else 1.0
        if rnd.random() > 0.18:
            idx = max(0, min(len(notas) - 1, idx + rnd.choice((-2, -1, -1, 1, 1, 2))))
            sumar(buf, t * tiempo, pulso(frecuencia(notas[idx]), 1.6, vol=0.32, caida=caida), circular=True)
        t += paso
    progresion = [0, escala[3] - 12, escala[2] - 12, escala[4] - 12]
    for c in range(compases):
        base = raiz - 12 + progresion[c % len(progresion)]
        for golpe in range(0, 4, bajo_cada):
            inicio = (c * 4 + golpe) * tiempo
            if pulso_bajo:
                sumar(buf, inicio, pulso(frecuencia(base), tiempo * 0.95, vol=0.3, armonicos=(1.0, 0.4), caida=5), circular=True)
            else:
                sumar(buf, inicio, triangular(frecuencia(base), bajo_cada * tiempo, vol=0.16, ataque=0.15, liberar=0.3), circular=True)
    guardar(f"musica-{nombre}", buf, 0.6)


if __name__ == "__main__":
    efectos()
    mayor_pent = (0, 2, 4, 7, 9)          # tranquila
    menor_pent = (0, 3, 5, 7, 10)         # concentrada
    miyako = (0, 1, 5, 7, 8)              # escala japonesa in: tensa
    musica("facil", mayor_pent, 60, bpm=80, compases=8, caida=2.2, bajo_cada=4, semilla=11)
    musica("normal", menor_pent, 62, bpm=96, compases=8, caida=2.8, bajo_cada=2, semilla=22)
    musica("dificil", miyako, 64, bpm=120, compases=8, caida=3.5, bajo_cada=1, semilla=33, pulso_bajo=True)
