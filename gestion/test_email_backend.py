import json
from smtplib import SMTPException
from unittest.mock import patch
from urllib.error import URLError

from django.core.mail import EmailMessage
from django.test import SimpleTestCase, override_settings

from .email_backend import BrevoEmailBackend


@override_settings(BREVO_API_KEY="clave-ficticia-de-prueba", EMAIL_TIMEOUT=10)
class CorreoBrevoTests(SimpleTestCase):
    @patch("gestion.email_backend.urlopen")
    def test_correo_por_https_con_clave_privada_y_enlace_de_recuperacion(self, enviar):
        enviar.return_value.__enter__.return_value.status = 201
        mensaje = EmailMessage("Restablecer contraseña", "Enlace: https://front.example/?token=ejemplo", "Advance ICI <emisor@example.test>", ["usuario@example.test"])
        self.assertEqual(BrevoEmailBackend().send_messages([mensaje]), 1)
        peticion = enviar.call_args.args[0]
        self.assertEqual(peticion.full_url, "https://api.brevo.com/v3/smtp/email")
        self.assertEqual(peticion.get_header("Api-key"), "clave-ficticia-de-prueba")
        datos = json.loads(peticion.data)
        self.assertEqual(datos["to"], [{"email": "usuario@example.test"}])
        self.assertEqual(datos["textContent"], mensaje.body)

    @patch("gestion.email_backend.urlopen", side_effect=URLError("detalle privado del proveedor"))
    def test_fallo_del_proveedor_no_expone_datos_privados(self, enviar):
        mensaje = EmailMessage("Asunto", "token-secreto", "emisor@example.test", ["usuario@example.test"])
        with self.assertRaisesMessage(SMTPException, "No se pudo enviar el correo transaccional."):
            BrevoEmailBackend().send_messages([mensaje])
        self.assertEqual(BrevoEmailBackend(fail_silently=True).send_messages([mensaje]), 0)
