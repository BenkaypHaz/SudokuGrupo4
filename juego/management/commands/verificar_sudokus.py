"""Verifica cada plantilla guardada (caso de prueba S1).

    docker compose exec web python manage.py verificar_sudokus
"""
from django.core.management.base import BaseCommand, CommandError

from juego import sudoku
from juego.models import PlantillaSudoku
from juego.niveles import NIVELES


def problemas_de(plantilla):
    """Lista de problemas de una plantilla; vacía si es correcta."""
    nivel = NIVELES.get(plantilla.dificultad)
    if nivel is None or nivel.tamano != plantilla.tamano:
        return ["el tamaño no corresponde al nivel"]
    tamano = plantilla.tamano
    inicial = sudoku.deserializar(plantilla.tablero_inicial, tamano)
    solucion = sudoku.deserializar(plantilla.solucion, tamano)
    problemas = []
    if not sudoku.es_solucion_valida(solucion):
        problemas.append("la solución repite números en una fila, columna o bloque")
    pistas = sum(1 for fila in inicial for v in fila if v)
    if pistas != nivel.casillas_iniciales or pistas != plantilla.casillas_iniciales:
        problemas.append(f"tiene {pistas} casillas iniciales")
    if any(inicial[f][c] and inicial[f][c] != solucion[f][c] for f in range(tamano) for c in range(tamano)):
        problemas.append("el tablero inicial no coincide con la solución")
    if sudoku.contar_soluciones(inicial, 2) != 1:
        problemas.append("no tiene solución única")
    if plantilla.huella != sudoku.huella(tamano, plantilla.tablero_inicial):
        problemas.append("la huella no corresponde al tablero")
    return problemas


class Command(BaseCommand):
    help = "Comprueba solución única, sin repeticiones y número de pistas de cada plantilla."

    def handle(self, *args, **options):
        total, con_error = 0, 0
        for plantilla in PlantillaSudoku.objects.iterator():
            total += 1
            problemas = problemas_de(plantilla)
            if problemas:
                con_error += 1
                self.stdout.write(self.style.ERROR(f"{plantilla}: {'; '.join(problemas)}"))
        if con_error:
            raise CommandError(f"{con_error} de {total} plantillas con problemas")
        self.stdout.write(self.style.SUCCESS(f"{total} plantillas verificadas: todas correctas."))
