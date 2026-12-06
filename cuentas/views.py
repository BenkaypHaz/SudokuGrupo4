import json

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from juego.consultas import estadisticas_usuario
from juego.servicios import cerrar_partidas_vencidas

from .forms import InicioSesionForm, PerfilForm, RegistroForm
from .models import PerfilJugador


def registro(request):
    if request.user.is_authenticated:
        return redirect("juego:jugar")
    form = RegistroForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        usuario = form.save()
        login(request, usuario)
        messages.success(request, f"¡Bienvenido, {usuario.username}! Tu cuenta está lista.")
        return redirect("juego:jugar")
    return render(request, "cuentas/registro.html", {"form": form})


class IniciarSesion(LoginView):
    template_name = "cuentas/login.html"
    authentication_form = InicioSesionForm
    redirect_authenticated_user = True


def _perfil_de(usuario):
    perfil, _ = PerfilJugador.objects.get_or_create(user=usuario)
    return perfil


@login_required
def perfil(request):
    perfil = _perfil_de(request.user)
    form = PerfilForm(request.POST or None, instance=perfil)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Perfil actualizado.")
        return redirect("perfil")
    cerrar_partidas_vencidas(usuario=request.user)
    return render(request, "cuentas/perfil.html", {
        "form": form,
        "perfil": perfil,
        "estadisticas": estadisticas_usuario(request.user),
    })


@require_POST
def api_audio(request):
    """Guarda en el perfil el volumen de música y efectos y el silencio."""
    if not request.user.is_authenticated:
        return JsonResponse({"error": "no_autenticado"}, status=401)
    try:
        datos = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "json_invalido"}, status=400)
    if not isinstance(datos, dict):
        return JsonResponse({"error": "json_invalido"}, status=400)

    perfil = _perfil_de(request.user)
    for campo in ("volumen_musica", "volumen_efectos"):
        if campo in datos:
            valor = datos[campo]
            if isinstance(valor, bool) or not isinstance(valor, int) or not 0 <= valor <= 100:
                return JsonResponse({"error": "volumen_invalido", "campo": campo}, status=400)
            setattr(perfil, campo, valor)
    if "silenciado" in datos:
        if not isinstance(datos["silenciado"], bool):
            return JsonResponse({"error": "silenciado_invalido"}, status=400)
        perfil.silenciado = datos["silenciado"]
    perfil.save(update_fields=["volumen_musica", "volumen_efectos", "silenciado"])
    return JsonResponse(perfil.preferencias_audio())
