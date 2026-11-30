from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from gestion.cuentas import CambiarClaveView, CuentaViewSet, EstadoSistemaView
from gestion.autenticacion import IngresoView, SesionView, SalidaView, RecuperarClaveView, RestablecerClaveView
from gestion.views import ConsultasView
from gestion.views import ActaViewSet, DocumentoExpedienteViewSet, ExpedienteViewSet, PerfilActualView, ResumenView

router = DefaultRouter()
router.register("expedientes", ExpedienteViewSet, basename="expediente")
router.register("actas", ActaViewSet, basename="acta")
router.register("documentos", DocumentoExpedienteViewSet, basename="documento")
router.register("cuentas", CuentaViewSet, basename="cuenta")

urlpatterns = [
    path("api/consultas/", ConsultasView.as_view(), name="consultas"),
    path("api/auth/ingresar/", IngresoView.as_view(), name="ingresar"),
    path("api/auth/sesion/", SesionView.as_view(), name="sesion"),
    path("api/auth/salir/", SalidaView.as_view(), name="salir"),
    path("api/auth/recuperar/", RecuperarClaveView.as_view(), name="recuperar"),
    path("api/auth/restablecer/", RestablecerClaveView.as_view(), name="restablecer"),
    path("admin/", admin.site.urls),
    path("api/", include(router.urls)),
    path("api/mi-perfil/", PerfilActualView.as_view(), name="mi-perfil"),
    path("api/resumen/", ResumenView.as_view(), name="resumen"),
    path("api/cambiar-clave/", CambiarClaveView.as_view(), name="cambiar-clave"),
    path("api/estado/", EstadoSistemaView.as_view(), name="estado-sistema"),
    path("api-auth/", include("rest_framework.urls")),
]
