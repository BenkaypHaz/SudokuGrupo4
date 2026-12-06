from django.contrib import admin
from django.urls import include, path

from cuentas import views as cuentas_views

admin.site.site_header = "Sudoku · Administración"
admin.site.site_title = "Sudoku"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("cuentas/", include("cuentas.urls")),
    path("perfil/", cuentas_views.perfil, name="perfil"),
    path("api/perfil/audio/", cuentas_views.api_audio, name="api_audio"),
    path("", include("juego.urls")),
]
