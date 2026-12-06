import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone


class Dificultad(models.TextChoices):
    FACIL = "facil", "Fácil"
    NORMAL = "normal", "Normal"
    DIFICIL = "dificil", "Difícil"


class EstadoPartida(models.TextChoices):
    EN_CURSO = "EN_CURSO", "En curso"
    GANADA = "GANADA", "Ganada"
    PERDIDA = "PERDIDA", "Perdida"
    TIEMPO_AGOTADO = "TIEMPO_AGOTADO", "Tiempo agotado"
    ABANDONADA = "ABANDONADA", "Abandonada"


class PlantillaSudoku(models.Model):
    """Biblioteca de tableros generados por `manage.py generar_sudokus`.

    Una plantilla se reutiliza en muchas partidas. La solución nunca sale del servidor
    mientras la partida está en curso.
    """

    tamano = models.PositiveSmallIntegerField(choices=[(6, "6 × 6"), (9, "9 × 9")])
    dificultad = models.CharField(max_length=10, choices=Dificultad.choices)
    casillas_iniciales = models.PositiveSmallIntegerField()
    tablero_inicial = models.CharField(max_length=81, help_text="Dígitos fila por fila; 0 = vacía")
    solucion = models.CharField(max_length=81)
    huella = models.CharField(max_length=64, unique=True, help_text="SHA-256 del tablero inicial")
    tiempo_generacion_ms = models.FloatField(default=0)
    creada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "plantilla de sudoku"
        verbose_name_plural = "plantillas de sudoku"
        ordering = ["dificultad", "id"]
        indexes = [models.Index(fields=["dificultad"], name="plantilla_dificultad_idx")]

    def __str__(self):
        return f"#{self.pk} {self.get_dificultad_display()} ({self.casillas_iniciales} pistas)"


class Partida(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="partidas"
    )
    dificultad = models.CharField(max_length=10, choices=Dificultad.choices)
    estado = models.CharField(
        max_length=15, choices=EstadoPartida.choices, default=EstadoPartida.EN_CURSO
    )
    inicio_servidor = models.DateTimeField(default=timezone.now)
    limite_segundos = models.PositiveIntegerField()
    fin_servidor = models.DateTimeField(null=True, blank=True)
    duracion_segundos = models.PositiveIntegerField(null=True, blank=True)
    puntaje = models.PositiveIntegerField(default=0)
    errores = models.PositiveSmallIntegerField(default=0)
    movimientos = models.PositiveIntegerField(default=0)
    # Estado privado: plantilla_id, tablero_actual, pistas, reveladas, detalle del puntaje.
    estado_juego = models.JSONField(default=dict)
    # Semilla de la permutación de dígitos aplicada a la plantilla.
    semilla = models.BigIntegerField()

    class Meta:
        ordering = ["-inicio_servidor"]
        constraints = [
            models.UniqueConstraint(
                fields=["usuario"],
                condition=Q(estado="EN_CURSO"),
                name="una_partida_en_curso_por_usuario",
            ),
        ]
        indexes = [
            models.Index(fields=["dificultad", "estado", "puntaje"], name="partida_clasificacion_idx"),
            models.Index(fields=["usuario", "-inicio_servidor"], name="partida_historial_idx"),
        ]

    def __str__(self):
        return f"{self.usuario} · {self.get_dificultad_display()} · {self.get_estado_display()}"

    @property
    def en_curso(self):
        return self.estado == EstadoPartida.EN_CURSO

    @property
    def ganada(self):
        return self.estado == EstadoPartida.GANADA

    def get_absolute_url(self):
        return reverse("juego:partida", args=[self.pk])

    def get_resultado_url(self):
        return reverse("juego:resultado", args=[self.pk])


class Movimiento(models.Model):
    """Una jugada aceptada por el servidor. El número de secuencia la hace idempotente."""

    class Tipo(models.TextChoices):
        NUMERO = "numero", "Número"
        PISTA = "pista", "Pista"

    partida = models.ForeignKey(Partida, on_delete=models.CASCADE, related_name="jugadas")
    numero = models.PositiveIntegerField()
    tipo = models.CharField(max_length=10, choices=Tipo.choices)
    datos = models.JSONField(default=dict)       # {f, c, valor, correcto}
    respuesta = models.JSONField(default=dict)   # se devuelve igual si llega repetida
    creado_en = models.DateTimeField(auto_now_add=True)
    aceptado = models.BooleanField(default=False)  # el número quedó fijo en el tablero

    class Meta:
        ordering = ["partida", "numero"]
        constraints = [
            models.UniqueConstraint(fields=["partida", "numero"], name="movimiento_unico_por_numero"),
        ]

    def __str__(self):
        return f"{self.partida_id} #{self.numero} {self.tipo}"
