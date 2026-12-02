import uuid
from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models


class Transaccion(models.Model):
    class Tipo(models.TextChoices):
        INGRESO = "INGRESO", "Ingreso"
        GASTO = "GASTO", "Gasto"

    class Categoria(models.TextChoices):
        COMIDA = "Comida"
        TRANSPORTE = "Transporte"
        SERVICIOS = "Servicios"
        OCIO = "Ocio"
        SALUD = "Salud"
        EDUCACION = "Educación", "Educación"
        SUELDO = "Sueldo"
        OTROS = "Otros"

    tipo = models.CharField(max_length=7, choices=Tipo.choices)
    monto = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    moneda = models.CharField(max_length=5, default="PEN", choices=[("PEN", "Sol peruano")])
    categoria = models.CharField(max_length=12, choices=Categoria.choices)
    descripcion = models.CharField(max_length=200)
    fecha = models.DateTimeField(auto_now_add=True, db_index=True)
    solicitud_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)

    class Meta:
        ordering = ["-fecha", "-pk"]
        verbose_name = "transacción"
        verbose_name_plural = "transacciones"
        constraints = [
            models.CheckConstraint(condition=models.Q(monto__gt=0), name="monto_positivo"),
            models.CheckConstraint(condition=models.Q(moneda="PEN"), name="moneda_pen"),
        ]

    def __str__(self):
        return f"{self.get_tipo_display()} · {self.descripcion}"
