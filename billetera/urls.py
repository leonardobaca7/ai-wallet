from django.conf import settings
from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.http import FileResponse, HttpResponse
from django.urls import path
from django.views.decorators.http import require_safe

from movimientos import views


@require_safe
def manifest(request):
    return FileResponse(
        (settings.BASE_DIR / "pwa" / "manifest.json").open("rb"),
        content_type="application/manifest+json",
        headers={"Cache-Control": "no-cache"},
    )


@require_safe
def service_worker(request):
    return FileResponse(
        (settings.BASE_DIR / "pwa" / "service-worker.js").open("rb"),
        content_type="application/javascript",
        headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"},
    )


@require_safe
def salud(request):
    return HttpResponse("OK", content_type="text/plain")


urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("ingresar/", LoginView.as_view(template_name="login.html"), name="login"),
    path("salir/", LogoutView.as_view(), name="logout"),
    path("admin/", admin.site.urls),
    path("movimientos/registrar/", views.registrar, name="registrar"),
    path("movimientos/<int:pk>/eliminar/", views.eliminar, name="eliminar"),
    path("api/resumen-semanal/", views.resumen_semanal, name="resumen_semanal"),
    path("manifest.json", manifest, name="manifest"),
    path("service-worker.js", service_worker, name="service_worker"),
    path("salud/", salud, name="salud"),
]
