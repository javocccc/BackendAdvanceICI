"""Matías 1: sesión real por HTTP, revocación y orígenes permitidos."""
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient


@override_settings(SECURE_SSL_REDIRECT=False)
class SesionIntegradaTests(TestCase):
    def setUp(self):
        cache.clear()
        self.clave = "SoloParaPruebas!862"
        self.usuario = get_user_model().objects.create_superuser("admin", "admin@example.test", self.clave)
        self.api = APIClient()

    def ingresar(self):
        respuesta = self.api.post("/api/auth/ingresar/", {"email": self.usuario.email, "password": self.clave}, format="json")
        self.assertEqual(respuesta.status_code, 200, respuesta.data)
        self.api.credentials(HTTP_AUTHORIZATION=f'Token {respuesta.data["token"]}')
        return respuesta

    def test_ingreso_perfil_y_salida_revocan_token(self):
        sesion = self.ingresar()
        self.assertNotIn("password", sesion.data["usuario"])
        self.assertEqual(sesion.data["usuario"]["rol"], "administrador")
        self.assertEqual(self.api.get("/api/auth/sesion/").status_code, 200)
        self.assertEqual(self.api.post("/api/auth/salir/").status_code, 204)
        self.assertEqual(self.api.get("/api/auth/sesion/").status_code, 401)

    def test_credenciales_incorrectas_y_anonimo(self):
        self.assertEqual(self.api.get("/api/expedientes/").status_code, 401)
        respuesta = self.api.post("/api/auth/ingresar/", {"email": self.usuario.email, "password": "incorrecta"}, format="json")
        self.assertEqual(respuesta.status_code, 401)

    def test_cuenta_desactivada_rechaza_token_existente(self):
        self.ingresar()
        self.usuario.perfil.activo = False
        self.usuario.perfil.save()
        self.assertEqual(self.api.get("/api/auth/sesion/").status_code, 401)

    def test_token_vencido_y_nuevo_ingreso_revoca_el_anterior(self):
        anterior = self.ingresar().data["token"]
        self.ingresar()
        self.assertFalse(Token.objects.filter(key=anterior).exists())
        Token.objects.filter(user=self.usuario).update(created=timezone.now() - timedelta(hours=9))
        self.assertEqual(self.api.get("/api/auth/sesion/").status_code, 401)

    @override_settings(CORS_ALLOWED_ORIGINS=["http://127.0.0.1:5173"])
    def test_cors_permite_solo_el_origen_concreto(self):
        correcto = self.api.options("/api/expedientes/", HTTP_ORIGIN="http://127.0.0.1:5173", HTTP_ACCESS_CONTROL_REQUEST_METHOD="GET", HTTP_ACCESS_CONTROL_REQUEST_HEADERS="authorization")
        self.assertEqual(correcto.headers["Access-Control-Allow-Origin"], "http://127.0.0.1:5173")
        self.assertIn("authorization", correcto.headers["Access-Control-Allow-Headers"])
        ajeno = self.api.options("/api/expedientes/", HTTP_ORIGIN="https://ajeno.example", HTTP_ACCESS_CONTROL_REQUEST_METHOD="GET")
        self.assertNotIn("Access-Control-Allow-Origin", ajeno.headers)

    def test_limite_de_intentos(self):
        for _ in range(10):
            self.api.post("/api/auth/ingresar/", {"email": "nadie@example.test", "password": "incorrecta"}, format="json")
        self.assertEqual(self.api.post("/api/auth/ingresar/", {}, format="json").status_code, 429)
