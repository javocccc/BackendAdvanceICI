"""Archivos privados, administración y recuperación de contraseña."""
import shutil
import tempfile
from datetime import date
from urllib.parse import parse_qs, urlsplit
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient
from .models import Acta, Expediente


@override_settings(SECURE_SSL_REDIRECT=False, EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", FRONTEND_URL="https://front.example/")
class ArchivosYCuentasTests(TestCase):
    def setUp(self):
        cache.clear()
        self.media = tempfile.mkdtemp()
        self.config = override_settings(MEDIA_ROOT=self.media)
        self.config.enable()
        self.addCleanup(self.config.disable)
        self.addCleanup(shutil.rmtree, self.media, ignore_errors=True)
        self.usuario = get_user_model().objects.create_superuser("admin", "admin@example.test", "PruebaSegura!862")
        self.expediente = Expediente.objects.create(nombre="Camila Rojas", rut="12.345.678-5", anio_egreso=2026, semestre_egreso=1, fecha_examen=date(2026, 11, 1))
        self.api = APIClient()
        self.token = Token.objects.create(user=self.usuario)
        self.api.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")

    def test_carga_descarga_reemplazo_y_eliminacion(self):
        archivo = SimpleUploadedFile("acta.docx", b"contenido original", content_type="application/octet-stream")
        respuesta = self.api.post("/api/actas/", {"expediente": self.expediente.pk, "archivo": archivo}, format="multipart")
        self.assertEqual(respuesta.status_code, 201, respuesta.data)
        pk = respuesta.data["id"]
        descarga = self.api.get(f"/api/actas/{pk}/descargar/")
        self.assertEqual(b"".join(descarga.streaming_content), b"contenido original")
        nuevo = SimpleUploadedFile("reemplazo.txt", b"actualizado")
        self.assertEqual(self.api.patch(f"/api/actas/{pk}/", {"archivo": nuevo}, format="multipart").status_code, 200)
        self.assertEqual(self.api.get(f"/api/expedientes/{self.expediente.pk}/").data["acta"]["nombre_original"], "reemplazo.txt")
        self.assertEqual(self.api.delete(f"/api/actas/{pk}/").status_code, 204)
        self.assertFalse(Acta.objects.exists())

    def test_estudiante_ajeno_no_descarga_acta(self):
        acta = Acta.objects.create(expediente=self.expediente, nombre_original="privada.txt", archivo=SimpleUploadedFile("privada.txt", b"privado"), cargada_por=self.usuario)
        estudiante = get_user_model().objects.create_user("otro", "otro@example.test", "PruebaSegura!862")
        token = Token.objects.create(user=estudiante)
        self.api.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        self.assertEqual(self.api.get(f"/api/actas/{acta.pk}/descargar/").status_code, 404)

    def test_cuenta_se_crea_con_hash_y_no_expone_password(self):
        respuesta = self.api.post("/api/cuentas/", {"email": "nueva@example.test", "nombre": "Ana Rojas", "rol": "coordinador", "password": "TemporalSegura!963"}, format="json")
        self.assertEqual(respuesta.status_code, 201, respuesta.data)
        self.assertNotIn("password", respuesta.data)
        cuenta = get_user_model().objects.get(email="nueva@example.test")
        self.assertTrue(cuenta.check_password("TemporalSegura!963"))
        self.assertNotEqual(cuenta.password, "TemporalSegura!963")
        self.assertEqual(self.api.delete(f"/api/cuentas/{self.usuario.perfil.pk}/").status_code, 400)

    def test_recuperacion_generica_enlace_de_un_uso_revoca_sesiones(self):
        self.api.credentials()
        existente = self.api.post("/api/auth/recuperar/", {"email": self.usuario.email}, format="json")
        desconocido = self.api.post("/api/auth/recuperar/", {"email": "nadie@example.test"}, format="json")
        self.assertEqual(existente.data, desconocido.data)
        self.assertEqual(len(mail.outbox), 1)
        enlace = mail.outbox[0].body.splitlines()[-1]
        datos = parse_qs(urlsplit(enlace).query)
        cuerpo = {"uid": datos["uid"][0], "token": datos["token"][0], "password": "NuevaSegura!753"}
        self.assertEqual(self.api.post("/api/auth/restablecer/", cuerpo, format="json").status_code, 200)
        self.assertFalse(Token.objects.filter(user=self.usuario).exists())
        self.assertEqual(self.api.post("/api/auth/restablecer/", cuerpo, format="json").status_code, 400)

    def test_cambiar_clave_revoca_el_token(self):
        respuesta = self.api.post("/api/cambiar-clave/", {"clave_actual": "PruebaSegura!862", "clave_nueva": "OtraClaveSegura!753"}, format="json")
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(self.api.get("/api/auth/sesion/").status_code, 401)
