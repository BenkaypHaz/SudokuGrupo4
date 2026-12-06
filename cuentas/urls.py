from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

app_name = "cuentas"

urlpatterns = [
    path("registro/", views.registro, name="registro"),
    path("login/", views.IniciarSesion.as_view(), name="login"),
    # En Django 5 LogoutView solo acepta POST.
    path("logout/", LogoutView.as_view(), name="logout"),
]
