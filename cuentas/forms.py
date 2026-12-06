from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

from .models import PerfilJugador


class RegistroForm(UserCreationForm):
    email = forms.EmailField(
        label="Correo electrónico",
        help_text="Un correo válido; no se comparte con nadie.",
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Ya existe una cuenta con ese correo.")
        return email


class InicioSesionForm(AuthenticationForm):
    error_messages = {
        "invalid_login": "Usuario o contraseña incorrectos.",
        "inactive": "Esta cuenta está inactiva.",
    }


class RangoInput(forms.NumberInput):
    input_type = "range"


class PerfilForm(forms.ModelForm):
    class Meta:
        model = PerfilJugador
        fields = ("alias", "volumen_musica", "volumen_efectos", "silenciado")
        labels = {
            "alias": "Alias público",
            "volumen_musica": "Volumen de la música",
            "volumen_efectos": "Volumen de los efectos",
            "silenciado": "Silenciar todo el audio",
        }
        help_texts = {"alias": "Nombre que aparece en la clasificación (opcional)."}
        widgets = {
            "volumen_musica": RangoInput(attrs={"min": 0, "max": 100, "step": 5}),
            "volumen_efectos": RangoInput(attrs={"min": 0, "max": 100, "step": 5}),
        }
