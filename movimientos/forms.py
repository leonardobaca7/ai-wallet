from django import forms


class RegistroForm(forms.Form):
    frase = forms.CharField(
        max_length=500,
        label="Describe tu movimiento",
        widget=forms.Textarea(attrs={
            "rows": 3,
            "placeholder": "Ej. Gasté 18.50 en el almuerzo",
            "aria-describedby": "registro-estado",
        }),
        error_messages={"required": "Escribe o dicta un movimiento.", "max_length": "Usa hasta 500 caracteres."},
    )
    solicitud_id = forms.UUIDField(widget=forms.HiddenInput)
