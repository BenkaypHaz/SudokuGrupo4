from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import PerfilJugador


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def crear_perfil(sender, instance, created, **kwargs):
    """Todo usuario (registro, admin o createsuperuser) recibe su perfil."""
    if created:
        PerfilJugador.objects.get_or_create(user=instance)
