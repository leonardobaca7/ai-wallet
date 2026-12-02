import uuid
from datetime import datetime, time, timedelta
from decimal import Decimal
from hmac import compare_digest

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q, Sum
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST, require_safe

from .forms import RegistroForm
from .models import Transaccion
from .services import EntradaInvalida, GeminiNoDisponible, analizar_resumen, interpretar_transaccion


def soles(monto):
    return f"{monto:.2f}"


def sumar(queryset):
    totales = queryset.aggregate(
        ingresos=Sum("monto", filter=Q(tipo=Transaccion.Tipo.INGRESO), default=Decimal("0.00")),
        gastos=Sum("monto", filter=Q(tipo=Transaccion.Tipo.GASTO), default=Decimal("0.00")),
    )
    return {**totales, "saldo": totales["ingresos"] - totales["gastos"]}


def resumen_actual():
    hoy = timezone.localdate()
    lunes = hoy - timedelta(days=hoy.weekday())
    proximo_lunes = lunes + timedelta(days=7)
    zona = timezone.get_current_timezone()
    semana = Transaccion.objects.filter(
        fecha__gte=datetime.combine(lunes, time.min, tzinfo=zona),
        fecha__lt=datetime.combine(proximo_lunes, time.min, tzinfo=zona),
    )
    return {
        "totales": {clave: soles(valor) for clave, valor in sumar(semana).items()},
        "lunes": lunes,
        "domingo": proximo_lunes - timedelta(days=1),
    }


def formulario_nuevo():
    return RegistroForm(initial={"solicitud_id": uuid.uuid4()})


def contexto_panel():
    return {**resumen_actual(), "movimientos": Transaccion.objects.all()[:15]}


def es_htmx(request):
    return request.headers.get("HX-Request") == "true"


@never_cache
@login_required
@require_safe
def inicio(request):
    return render(request, "index.html", {**contexto_panel(), "form": formulario_nuevo()})


@never_cache
@login_required(redirect_field_name=None)
@require_POST
def registrar(request):
    form = RegistroForm(request.POST)
    aviso = ""
    if form.is_valid():
        solicitud_id = form.cleaned_data["solicitud_id"]
        try:
            if not Transaccion.objects.filter(solicitud_id=solicitud_id).exists():
                datos = interpretar_transaccion(form.cleaned_data["frase"])
                Transaccion.objects.get_or_create(solicitud_id=solicitud_id, defaults=datos.model_dump())
            aviso = "Movimiento registrado."
            form = formulario_nuevo()
        except EntradaInvalida as error:
            form.add_error("frase", str(error))
        except GeminiNoDisponible:
            form.add_error(None, "Gemini no está disponible en este momento. Vuelve a intentar.")
    elif form["solicitud_id"].errors:
        form = RegistroForm({"frase": request.POST.get("frase", ""), "solicitud_id": uuid.uuid4()})
        form.add_error(None, "El formulario caducó. Vuelve a enviarlo.")

    if es_htmx(request):
        if aviso:
            return render(request, "parciales/registro_actualizado.html", {
                **contexto_panel(), "form": form, "aviso_registro": aviso,
            })
        return render(request, "parciales/registro.html", {"form": form})
    if aviso:
        messages.success(request, aviso)
        return redirect("inicio")
    return render(request, "index.html", {**contexto_panel(), "form": form}, status=400)


@never_cache
@login_required(redirect_field_name=None)
@require_POST
def eliminar(request, pk):
    cantidad, _ = Transaccion.objects.filter(pk=pk).delete()
    aviso = "Movimiento eliminado." if cantidad else "El movimiento ya no está disponible."
    if es_htmx(request):
        return render(request, "parciales/eliminacion_actualizada.html", {
            **contexto_panel(), "aviso_movimientos": aviso,
        })
    messages.info(request, aviso)
    return redirect("inicio")


@never_cache
@require_GET
def resumen_semanal(request):
    token = request.GET.get("token", "")
    if not settings.CRON_TOKEN or not compare_digest(token.encode(), settings.CRON_TOKEN.encode()):
        return JsonResponse({"error": "No autorizado."}, status=403)

    hasta = timezone.now()
    desde = hasta - timedelta(days=7)
    recientes = Transaccion.objects.filter(fecha__gte=desde, fecha__lt=hasta)
    grupos = recientes.values("categoria", "tipo").annotate(total=Sum("monto")).order_by("categoria", "tipo")
    por_tipo = {tipo: Decimal("0.00") for tipo in Transaccion.Tipo.values}
    categorias = []
    for grupo in grupos:
        tipo = grupo["tipo"]
        total = grupo["total"]
        por_tipo[tipo] += total
        categorias.append({"categoria": grupo["categoria"], "tipo": tipo, "total": soles(total)})
    ingresos = por_tipo[Transaccion.Tipo.INGRESO]
    gastos = por_tipo[Transaccion.Tipo.GASTO]
    totales = {"ingresos": soles(ingresos), "gastos": soles(gastos), "saldo": soles(ingresos - gastos)}
    resumen = {"moneda": "PEN", **totales, "categorias": categorias}

    try:
        analisis = analizar_resumen(resumen)
    except GeminiNoDisponible:
        return JsonResponse({"error": "El análisis de Gemini no está disponible."}, status=503)

    desde_local = timezone.localtime(desde)
    hasta_local = timezone.localtime(hasta)
    cifras = f"Ingresos S/ {totales['ingresos']} · Gastos S/ {totales['gastos']} · Saldo S/ {totales['saldo']}"
    lineas_categorias = [f"• {fila['categoria']} ({fila['tipo'].lower()}) · S/ {fila['total']}" for fila in categorias]
    texto = "\n".join([
        f"Resumen semanal · {desde_local:%d/%m/%Y} al {hasta_local:%d/%m/%Y}",
        cifras, *lineas_categorias, "", analisis,
    ])
    return JsonResponse({
        "desde": desde_local.isoformat(), "hasta": hasta_local.isoformat(),
        **resumen, "analisis": analisis, "texto": texto,
    }, json_dumps_params={"ensure_ascii": False}, headers={"Referrer-Policy": "no-referrer"})
