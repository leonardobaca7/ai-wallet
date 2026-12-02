from django.contrib import admin

from .models import Transaccion


@admin.register(Transaccion)
class TransaccionAdmin(admin.ModelAdmin):
    list_display = ("descripcion", "tipo", "categoria", "monto", "moneda", "fecha")
    list_filter = ("tipo", "categoria", "fecha")
    search_fields = ("descripcion",)
    date_hierarchy = "fecha"
    readonly_fields = ("fecha",)
