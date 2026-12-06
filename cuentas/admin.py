from django.contrib import admin

from .models import PerfilJugador


@admin.register(PerfilJugador)
class PerfilJugadorAdmin(admin.ModelAdmin):
    list_display = ("user", "alias", "volumen_musica", "volumen_efectos", "silenciado")
    search_fields = ("user__username", "alias")
