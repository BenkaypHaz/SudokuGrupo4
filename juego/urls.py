from django.urls import path

from . import views

app_name = "juego"

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("instrucciones/", views.instrucciones, name="instrucciones"),
    path("jugar/", views.jugar, name="jugar"),
    path("partidas/nueva/", views.nueva_partida, name="nueva_partida"),
    path("partidas/<uuid:partida_id>/", views.partida, name="partida"),
    path("partidas/<uuid:partida_id>/resultado/", views.resultado, name="resultado"),
    path("historial/", views.historial, name="historial"),
    path("clasificacion/", views.clasificacion, name="clasificacion"),
    path("salud/", views.salud, name="salud"),
    path("api/partidas/<uuid:partida_id>/estado/", views.api_estado, name="api_estado"),
    path("api/partidas/<uuid:partida_id>/accion/", views.api_accion, name="api_accion"),
    path("api/partidas/<uuid:partida_id>/abandonar/", views.api_abandonar, name="api_abandonar"),
]
