"""Flujos de datos reales y permisos del sistema conectado."""
from datetime import date
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient
from .models import Acta, DocumentoExpediente, Expediente, RegistroAuditoria


@override_settings(SECURE_SSL_REDIRECT=False)
class ExpedientesIntegradosTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser("admin", "a@example.test", "PruebaSegura!862")
        self.coordinador = get_user_model().objects.create_user("coord", "c@example.test", "PruebaSegura!862")
        self.coordinador.perfil.rol = "coordinador"
        self.coordinador.perfil.save()
        self.estudiante = get_user_model().objects.create_user("alumno", "e@example.test", "PruebaSegura!862")
        self.expediente = Expediente.objects.create(nombre="Camila Rojas", rut="12.345.678-5", anio_egreso=2026, semestre_egreso=1, fecha_examen=date(2026, 11, 1), creado_por=self.admin)
        self.otro = Expediente.objects.create(nombre="Ana Soto", rut="11.111.111-1", anio_egreso=2025, semestre_egreso=2, fecha_examen=date(2026, 11, 2), creado_por=self.admin)
        self.estudiante.perfil.expediente = self.expediente
        self.estudiante.perfil.save()
        self.api = APIClient()

    def como(self, usuario):
        token, _ = Token.objects.get_or_create(user=usuario)
        self.api.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def test_busqueda_paginada_y_contrato_de_lectura(self):
        self.como(self.admin)
        respuesta = self.api.get("/api/expedientes/?search=Camila")
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.data["count"], 1)
        ficha = respuesta.data["results"][0]
        self.assertIn("acta", ficha)
        self.assertIn("historial_colegiatura", ficha)
        self.assertEqual(self.api.get("/api/resumen/").data["total"], 2)

    def test_estudiante_solo_accede_y_registra_consulta_de_su_ficha(self):
        self.como(self.estudiante)
        self.assertEqual(self.api.get("/api/expedientes/").data["count"], 1)
        self.assertEqual(self.api.get(f"/api/expedientes/{self.otro.pk}/").status_code, 404)
        self.assertEqual(self.api.post(f"/api/expedientes/{self.expediente.pk}/consulta/").status_code, 204)
        self.assertEqual(self.api.post(f"/api/expedientes/{self.otro.pk}/consulta/").status_code, 404)
        self.assertEqual(self.api.patch(f"/api/expedientes/{self.expediente.pk}/", {"nombre": "Otro Nombre"}, format="json").status_code, 403)
        self.assertEqual(self.api.get("/api/consultas/").status_code, 403)

    def test_estudiante_sin_expediente_no_recibe_datos_ajenos(self):
        self.estudiante.perfil.expediente = None
        self.estudiante.perfil.save()
        acta = Acta.objects.create(expediente=self.expediente, archivo="actas/ajena.txt", nombre_original="ajena.txt")
        documento = DocumentoExpediente.objects.create(expediente=self.expediente, archivo="documentos/ajeno.txt", nombre_original="ajeno.txt", tipo="txt", tamano=1)
        self.como(self.estudiante)
        self.assertIsNone(self.api.get("/api/auth/sesion/").data["expedienteId"])
        self.assertEqual(self.api.get("/api/expedientes/").data["count"], 0)
        self.assertEqual(self.api.get("/api/actas/").data["count"], 0)
        for ruta in (
            f"/api/expedientes/{self.expediente.pk}/",
            f"/api/expedientes/{self.expediente.pk}/historial-colegiatura/",
            f"/api/expedientes/{self.expediente.pk}/documentos/",
            f"/api/actas/{acta.pk}/descargar/",
            f"/api/documentos/{documento.pk}/descargar/",
        ):
            with self.subTest(ruta=ruta):
                self.assertEqual(self.api.get(ruta).status_code, 404)
        self.assertEqual(self.api.post(f"/api/expedientes/{self.expediente.pk}/consulta/").status_code, 404)

    def test_colegiatura_solo_administrador_e_historial_real(self):
        ruta = f"/api/expedientes/{self.expediente.pk}/colegiatura/"
        self.como(self.coordinador)
        self.assertEqual(self.api.post(ruta, {"estado_nuevo": "al-dia"}, format="json").status_code, 403)
        self.como(self.admin)
        self.assertEqual(self.api.post(ruta, {"estado_nuevo": "al-dia", "observacion": "Pago verificado"}, format="json").status_code, 200)
        ficha = self.api.get(f"/api/expedientes/{self.expediente.pk}/").data
        self.assertEqual(ficha["historial_colegiatura"][0]["observacion"], "Pago verificado")
        self.assertTrue(RegistroAuditoria.objects.filter(expediente=self.expediente, usuario=self.admin, accion="colegiatura").exists())
        self.assertEqual(self.api.post(ruta, {"estado_nuevo": "al-dia"}, format="json").status_code, 400)

    def test_edicion_invalida_no_modifica_la_base(self):
        self.como(self.coordinador)
        ruta = f"/api/expedientes/{self.expediente.pk}/"
        self.assertEqual(self.api.patch(ruta, {"rut": "12.345.678-9"}, format="json").status_code, 400)
        self.expediente.refresh_from_db()
        self.assertEqual(self.expediente.rut, "12.345.678-5")
        self.assertEqual(self.api.patch(ruta, {"nombre": "Camila Torres"}, format="json").status_code, 200)
        self.assertEqual(self.api.get(ruta).data["nombre"], "Camila Torres")
