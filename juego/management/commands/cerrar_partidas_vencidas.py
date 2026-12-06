"""Cierra como TIEMPO_AGOTADO las partidas EN_CURSO cuyo límite ya pasó.

El cierre también ocurre de forma perezosa en cada consulta; este comando es opcional
y puede ejecutarse periódicamente (por ejemplo, con cron en el servidor).
"""
from django.core.management.base import BaseCommand

from juego.servicios import cerrar_partidas_vencidas


class Command(BaseCommand):
    help = "Marca como TIEMPO_AGOTADO las partidas vencidas."

    def handle(self, *args, **options):
        cerradas = cerrar_partidas_vencidas()
        self.stdout.write(self.style.SUCCESS(f"Partidas cerradas por tiempo: {cerradas}"))
