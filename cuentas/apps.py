from django.apps import AppConfig


class CuentasConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "cuentas"
    verbose_name = "Cuentas"

    def ready(self):
        from . import signals  # noqa: F401  (registra el receptor post_save)
