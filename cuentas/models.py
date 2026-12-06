from django.conf import settings
from django.core.validators import MaxValueValidator
from django.db import models


class PerfilJugador(models.Model):
    """Datos del jugador que no están en django.contrib.auth. Se crea al registrarse."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="perfil"
    )
    alias = models.CharField(max_length=30, blank=True)
    volumen_musica = models.PositiveSmallIntegerField(default=50, validators=[MaxValueValidator(100)])
    volumen_efectos = models.PositiveSmallIntegerField(default=80, validators=[MaxValueValidator(100)])
    silenciado = models.BooleanField(default=False)

    class Meta:
        verbose_name = "perfil de jugador"
        verbose_name_plural = "perfiles de jugador"

    def __str__(self):
        return self.nombre_publico

    @property
    def nombre_publico(self):
        return self.alias or self.user.username

    def preferencias_audio(self):
        return {
            "volumen_musica": self.volumen_musica,
            "volumen_efectos": self.volumen_efectos,
            "silenciado": self.silenciado,
        }
