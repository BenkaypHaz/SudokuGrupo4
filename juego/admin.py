from django.contrib import admin

from .models import Movimiento, Partida, PlantillaSudoku


@admin.register(PlantillaSudoku)
class PlantillaSudokuAdmin(admin.ModelAdmin):
    list_display = ("id", "dificultad", "tamano", "casillas_iniciales", "tiempo_generacion_ms", "creada_en")
    list_filter = ("dificultad", "tamano")
    readonly_fields = ("huella", "creada_en")


class MovimientoInline(admin.TabularInline):
    model = Movimiento
    extra = 0
    fields = ("numero", "tipo", "datos", "aceptado", "creado_en")
    readonly_fields = fields
    can_delete = False


@admin.register(Partida)
class PartidaAdmin(admin.ModelAdmin):
    list_display = ("id", "usuario", "dificultad", "estado", "puntaje", "errores", "duracion_segundos", "inicio_servidor")
    list_filter = ("dificultad", "estado")
    search_fields = ("usuario__username", "id")
    readonly_fields = ("id", "inicio_servidor", "fin_servidor")
    inlines = [MovimientoInline]
