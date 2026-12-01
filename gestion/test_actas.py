import base64
import shutil
import tempfile
from datetime import date
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TransactionTestCase
from rest_framework.test import APIClient

from .models import Acta, Expediente


class ActasCualquierFormatoTests(TransactionTestCase):
    def setUp(self):
        carpeta = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, carpeta, True)
        ajustes = self.settings(MEDIA_ROOT=carpeta)
        ajustes.enable()
        self.addCleanup(ajustes.disable)
        self.usuario = get_user_model().objects.create_superuser("admin-actas", "admin@example.com", "ClaveSegura123!")
        self.expediente = Expediente.objects.create(
            nombre="Persona Prueba", rut="12.345.678-5", anio_egreso=2026,
            semestre_egreso=1, fecha_examen=date(2026, 11, 10), creado_por=self.usuario,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.usuario)

    def test_carga_y_descarga_cualquier_formato(self):
        for nombre in ("acta.pdf", "acta.docx", "acta.xlsx", "imagen.png", "datos.zip", "archivo.xyz", "sin-extension"):
            with self.subTest(nombre=nombre):
                contenido = b"bytes sin formato PDF obligatorio"
                respuesta = self.client.post("/api/actas/", {
                    "expediente": self.expediente.pk,
                    "archivo": SimpleUploadedFile(nombre, contenido, content_type="application/octet-stream"),
                }, format="multipart")
                self.assertEqual(respuesta.status_code, 201, respuesta.data)
                acta = Acta.objects.get(pk=respuesta.data["id"])
                self.assertEqual(acta.nombre_original, nombre)
                self.assertEqual(Path(acta.archivo.name).suffix, Path(nombre).suffix)
                descarga = self.client.get(f"/api/actas/{acta.pk}/descargar/")
                self.assertEqual(descarga.status_code, 200)
                self.assertTrue(descarga["Content-Disposition"].startswith("attachment;"))
                self.assertEqual(b"".join(descarga.streaming_content), contenido)
                descarga.close()
                self.assertEqual(self.client.delete(f"/api/actas/{acta.pk}/").status_code, 204)

    def test_base64_con_nombre_y_reemplazo_limpia_archivo_anterior(self):
        respuesta = self.client.post("/api/actas/", {
            "expediente": self.expediente.pk, "nombre_archivo": "acta.docx",
            "archivo_base64": base64.b64encode(b"documento inicial").decode(),
        }, format="json")
        self.assertEqual(respuesta.status_code, 201, respuesta.data)
        acta = Acta.objects.get(pk=respuesta.data["id"])
        anterior = acta.archivo.name
        reemplazo = self.client.patch(f"/api/actas/{acta.pk}/", {
            "nombre_archivo": "respaldo.zip", "archivo_base64": base64.b64encode(b"archivo nuevo").decode(),
        }, format="json")
        self.assertEqual(reemplazo.status_code, 200, reemplazo.data)
        acta.refresh_from_db()
        self.assertEqual(acta.nombre_original, "respaldo.zip")
        self.assertTrue(acta.archivo.name.endswith(".zip"))
        self.assertFalse(acta.archivo.storage.exists(anterior))

    def test_limites_vacio_y_diez_mb(self):
        for contenido in (b"", b"x" * (10 * 1024 * 1024)):
            respuesta = self.client.post("/api/actas/", {
                "expediente": self.expediente.pk,
                "archivo": SimpleUploadedFile("datos.bin", contenido),
            }, format="multipart")
            self.assertEqual(respuesta.status_code, 400, respuesta.data)
        self.assertEqual(Acta.objects.count(), 0)

    def test_nombre_base64_no_puede_contener_rutas(self):
        for nombre in ("../acta.txt", "carpeta\\acta.txt", "acta\x00.txt", "a" * 201):
            respuesta = self.client.post("/api/actas/", {
                "expediente": self.expediente.pk, "nombre_archivo": nombre,
                "archivo_base64": base64.b64encode(b"contenido").decode(),
            }, format="json")
            self.assertEqual(respuesta.status_code, 400, respuesta.data)
        self.assertEqual(Acta.objects.count(), 0)
