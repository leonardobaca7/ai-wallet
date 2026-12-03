import json
from datetime import datetime, timedelta
from unittest.mock import patch
from uuid import uuid4
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from google import genai
from google.genai import types
from httpx import MockTransport, Response

from .models import Transaccion
from .services import EntradaInvalida, GeminiNoDisponible, analizar_resumen, interpretar_transaccion


@override_settings(
    CRON_TOKEN="token-de-prueba",
    GEMINI_API_KEY="clave-de-prueba",
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    },
)
class BilleteraTests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.usuario = get_user_model().objects.create_user("billetera", password="prueba-1234-segura")

    def iniciar_sesion(self):
        self.client.get(reverse("login"))
        csrf = self.client.cookies["csrftoken"].value
        respuesta = self.client.post(reverse("login"), {
            "username": "billetera", "password": "prueba-1234-segura", "csrfmiddlewaretoken": csrf,
        })
        self.assertRedirects(respuesta, reverse("inicio"))
        return self.client.cookies["csrftoken"].value

    def respuesta_gemini(self, datos):
        def responder(request):
            self.assertIn("gemini-3.5-flash-lite:generateContent", request.url.path)
            cuerpo = json.loads(request.content)
            config = cuerpo["generationConfig"]
            self.assertEqual(config["responseMimeType"], "application/json")
            self.assertTrue(config.get("responseSchema") or config.get("responseJsonSchema"))
            return Response(200, json={"candidates": [{"content": {"role": "model", "parts": [
                {"text": json.dumps(datos)},
            ]}}]})

        cliente = genai.Client(api_key="clave-de-prueba", http_options=types.HttpOptions(
            client_args={"transport": MockTransport(responder)},
        ))
        return patch("movimientos.services.genai.Client", return_value=cliente)

    def test_registro_y_borrado_htmx_con_csrf_y_reenvio(self):
        self.assertRedirects(self.client.get(reverse("inicio")), "/ingresar/?next=/")
        csrf = self.iniciar_sesion()
        datos = {"frase": "Gasté 15.50 en almuerzo", "solicitud_id": uuid4()}
        self.assertEqual(self.client.post(reverse("registrar"), datos).status_code, 403)
        datos["csrfmiddlewaretoken"] = csrf
        with self.respuesta_gemini({
            "estado": "valida", "tipo": "GASTO", "monto": "15.50", "moneda": "PEN",
            "categoria": "Comida", "descripcion": "Almuerzo",
        }) as gemini:
            for _ in range(2):
                respuesta = self.client.post(reverse("registrar"), datos, HTTP_HX_REQUEST="true")
                self.assertContains(respuesta, 'id="totales" hx-swap-oob="outerHTML"')
                self.assertContains(respuesta, "S/ 15.50")
            gemini.assert_called_once()

        movimiento = Transaccion.objects.get()
        url = reverse("eliminar", args=[movimiento.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        respuesta = self.client.post(url, {"csrfmiddlewaretoken": csrf}, HTTP_HX_REQUEST="true")
        self.assertContains(respuesta, "Movimiento eliminado.")
        self.assertContains(respuesta, "S/ 0.00")
        self.assertFalse(Transaccion.objects.exists())

    def test_moneda_o_monto_invalido(self):
        with self.respuesta_gemini({
            "estado": "otra_moneda", "tipo": None, "monto": None, "moneda": None,
            "categoria": None, "descripcion": None,
        }), self.assertRaises(EntradaInvalida):
            interpretar_transaccion("Gasté 10 dólares")
        with self.respuesta_gemini({
            "estado": "valida", "tipo": "GASTO", "monto": "15.551", "moneda": "PEN",
            "categoria": "Comida", "descripcion": "Almuerzo",
        }), self.assertRaises(EntradaInvalida):
            interpretar_transaccion("Gasté 15.551 soles")

    def test_el_analisis_valida_las_cuatro_lineas(self):
        with self.respuesta_gemini({"lineas": ["Registra tu próximo gasto."]}):
            self.assertEqual(analizar_resumen({}), "Registra tu próximo gasto.")
        with self.respuesta_gemini({"lineas": ["Una línea"] * 5}), self.assertRaises(GeminiNoDisponible):
            analizar_resumen({})

    def test_semana_calendario_y_ventana_movil(self):
        self.iniciar_sesion()
        lima = ZoneInfo("America/Lima")
        ahora = datetime(2026, 12, 2, 12, tzinfo=lima)
        lunes = datetime(2026, 11, 30, tzinfo=lima)
        desde = ahora - timedelta(days=7)
        for fecha, tipo, monto in [
            (desde - timedelta(seconds=1), "GASTO", "99.00"),
            (desde, "GASTO", "20.00"),
            (lunes - timedelta(seconds=1), "GASTO", "10.00"),
            (lunes, "INGRESO", "100.00"),
            (ahora, "GASTO", "1.00"),
            (lunes + timedelta(days=7), "INGRESO", "500.00"),
        ]:
            movimiento = Transaccion.objects.create(tipo=tipo, monto=monto, categoria="Otros", descripcion="Prueba")
            Transaccion.objects.filter(pk=movimiento.pk).update(fecha=fecha)

        with patch("movimientos.views.timezone.now", return_value=ahora):
            inicio = self.client.get(reverse("inicio"))
            self.assertEqual(inicio.context["totales"], {"ingresos": "100.00", "gastos": "1.00", "saldo": "99.00"})
            url = reverse("resumen_semanal")
            self.assertEqual(self.client.get(url, {"token": "incorrecto"}).status_code, 403)
            with patch("movimientos.views.analizar_resumen", return_value="Planifica tus gastos.") as ia:
                respuesta = self.client.get(url, {"token": "token-de-prueba"})
                self.assertEqual(respuesta.status_code, 200)
                self.assertIn("no-store", respuesta.headers["Cache-Control"])
                self.assertEqual(respuesta.json()["saldo"], "70.00")
                self.assertEqual(ia.call_args.args[0]["categorias"], [
                    {"categoria": "Otros", "tipo": "GASTO", "total": "30.00"},
                    {"categoria": "Otros", "tipo": "INGRESO", "total": "100.00"},
                ])

    @override_settings(CRON_TOKEN="")
    def test_token_vacio_falla_cerrado(self):
        self.assertEqual(self.client.get(reverse("resumen_semanal"), {"token": ""}).status_code, 403)

    def test_pwa_publica_y_sin_cache_privada(self):
        manifest = self.client.get(reverse("manifest"))
        contenido = json.loads(b"".join(manifest.streaming_content))
        self.assertEqual(manifest.headers["Content-Type"], "application/manifest+json")
        self.assertEqual(contenido["display"], "standalone")
        worker = self.client.get(reverse("service_worker"))
        self.assertEqual(worker.headers["Service-Worker-Allowed"], "/")
        self.iniciar_sesion()
        self.assertIn("no-store", self.client.get(reverse("inicio")).headers["Cache-Control"])
