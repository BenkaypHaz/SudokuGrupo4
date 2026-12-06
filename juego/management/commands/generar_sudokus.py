"""Genera la biblioteca de tableros con solución única y la guarda en PostgreSQL.

La generación es el proceso pesado de CPU del proyecto y se ejecuta aparte del juego:

    docker compose exec web python manage.py generar_sudokus
    docker compose exec web python manage.py generar_sudokus --cantidad 300   # para medir con docker stats
"""
import os
import random
import time

from django.core.management.base import BaseCommand, CommandError

from juego import sudoku
from juego.models import PlantillaSudoku
from juego.niveles import NIVELES


class Command(BaseCommand):
    help = "Genera plantillas de Sudoku con solución única (backtracking + excavación)."

    def add_arguments(self, parser):
        parser.add_argument("--cantidad", type=int, default=20,
                            help="Plantillas nuevas por nivel (por defecto 20).")
        parser.add_argument("--nivel", choices=[*NIVELES, "todos"], default="todos")
        parser.add_argument("--semilla", type=int, default=None,
                            help="Semilla para reproducir exactamente la misma generación.")
        parser.add_argument("--detalle", action="store_true",
                            help="Muestra el tiempo de cada plantilla.")

    def handle(self, *args, cantidad, nivel, semilla, detalle, **options):
        if cantidad < 1:
            raise CommandError("--cantidad debe ser mayor que 0")
        rng = random.Random(semilla)
        niveles = list(NIVELES.values()) if nivel == "todos" else [NIVELES[nivel]]

        self.stdout.write(f"Proceso {os.getpid()} · CPU disponibles: {os.cpu_count()}")
        inicio_pared, inicio_cpu = time.perf_counter(), time.process_time()
        resumen = []
        for niv in niveles:
            tiempos, duplicadas, intentos = [], 0, 0
            nivel_pared, nivel_cpu = time.perf_counter(), time.process_time()
            while len(tiempos) < cantidad:
                t0 = time.perf_counter()
                inicial, solucion, usados = sudoku.generar_sudoku(niv.tamano, niv.casillas_iniciales, rng)
                ms = (time.perf_counter() - t0) * 1000
                intentos += usados
                cadena = sudoku.serializar(inicial)
                _, creada = PlantillaSudoku.objects.get_or_create(
                    huella=sudoku.huella(niv.tamano, cadena),
                    defaults={
                        "tamano": niv.tamano,
                        "dificultad": niv.clave,
                        "casillas_iniciales": niv.casillas_iniciales,
                        "tablero_inicial": cadena,
                        "solucion": sudoku.serializar(solucion),
                        "tiempo_generacion_ms": round(ms, 3),
                    },
                )
                if not creada:
                    duplicadas += 1
                    continue
                tiempos.append(ms)
                if detalle:
                    self.stdout.write(f"  {niv.nombre:<8} #{len(tiempos):>4}  {ms:8.2f} ms  intentos={usados}")
            pared = time.perf_counter() - nivel_pared
            cpu = time.process_time() - nivel_cpu
            total_bd = PlantillaSudoku.objects.filter(dificultad=niv.clave).count()
            resumen.append((niv, tiempos, pared, cpu, duplicadas, intentos, total_bd))

        self.stdout.write("")
        self.stdout.write(f"{'Nivel':<8} {'Nuevas':>6} {'Prom ms':>8} {'Mín ms':>8} {'Máx ms':>8} "
                          f"{'Pared s':>8} {'CPU s':>7} {'Dup':>4} {'En BD':>6}")
        for niv, tiempos, pared, cpu, duplicadas, intentos, total_bd in resumen:
            self.stdout.write(
                f"{niv.nombre:<8} {len(tiempos):>6} {sum(tiempos) / len(tiempos):>8.2f} "
                f"{min(tiempos):>8.2f} {max(tiempos):>8.2f} {pared:>8.2f} {cpu:>7.2f} "
                f"{duplicadas:>4} {total_bd:>6}"
            )
        pared_total = time.perf_counter() - inicio_pared
        cpu_total = time.process_time() - inicio_cpu
        uso = 100 * cpu_total / pared_total if pared_total else 0
        self.stdout.write(self.style.SUCCESS(
            f"Total: {pared_total:.2f} s de reloj, {cpu_total:.2f} s de CPU (aprox. {uso:.0f} % de un núcleo)."
        ))
