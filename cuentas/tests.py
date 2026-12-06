import json

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import PerfilJugador


@override_settings(SECURE_SSL_REDIRECT=False)
class CuentasTests(TestCase):
    def registrar(self, **cambios):
        datos = {
            "username": "jugador1",
            "email": "jugador1@ejemplo.com",
            "password1": "Tablero.Seguro.2026",
            "password2": "Tablero.Seguro.2026",
        }
        datos.update(cambios)
        return self.client.post(reverse("cuentas:registro"), datos)

    def test_c01_registro_valido_crea_usuario_perfil_e_inicia_sesion(self):
        r = self.registrar()
        self.assertRedirects(r, reverse("juego:jugar"))
        usuario = User.objects.get(username="jugador1")
        self.assertTrue(PerfilJugador.objects.filter(user=usuario).exists())
        self.assertEqual(int(self.client.session["_auth_user_id"]), usuario.pk)

    def test_c01_registro_invalido_muestra_errores(self):
        self.registrar()
        self.client.logout()
        repetido = self.registrar(email="otro@ejemplo.com")
        self.assertTrue(repetido.context["form"].errors["username"])
        debil = self.registrar(username="jugador2", email="j2@ejemplo.com", password1="123", password2="123")
        self.assertTrue(debil.context["form"].errors["password2"])
        sin_correo = self.registrar(username="jugador3", email="no-es-correo")
        self.assertTrue(sin_correo.context["form"].errors["email"])
        self.assertEqual(User.objects.count(), 1)

    def test_c02_cierre_de_sesion_por_post(self):
        User.objects.create_user("ana", "ana@ejemplo.com", "Tablero.Seguro.2026")
        self.client.login(username="ana", password="Tablero.Seguro.2026")
        self.assertEqual(self.client.get(reverse("cuentas:logout")).status_code, 405)  # GET no cierra
        self.client.post(reverse("cuentas:logout"))
        r = self.client.get(reverse("juego:jugar"))
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r.url.startswith(reverse("cuentas:login")))

    def test_c12_preferencias_de_audio_se_guardan_en_el_perfil(self):
        usuario = User.objects.create_user("ana", "ana@ejemplo.com", "Tablero.Seguro.2026")
        self.client.force_login(usuario)
        url = reverse("api_audio")
        r = self.client.post(url, json.dumps({"volumen_musica": 20, "volumen_efectos": 65, "silenciado": True}),
                             content_type="application/json")
        self.assertEqual(r.status_code, 200)
        perfil = PerfilJugador.objects.get(user=usuario)
        self.assertEqual((perfil.volumen_musica, perfil.volumen_efectos, perfil.silenciado), (20, 65, True))
        invalido = self.client.post(url, json.dumps({"volumen_musica": 150}), content_type="application/json")
        self.assertEqual(invalido.status_code, 400)
