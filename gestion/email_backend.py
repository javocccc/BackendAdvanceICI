"""Correos transaccionales por HTTPS para alojamientos sin acceso SMTP."""
import json
from email.utils import parseaddr
from smtplib import SMTPException
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend


class BrevoEmailBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        enviados = 0
        for mensaje in email_messages:
            if not mensaje.recipients():
                continue
            try:
                if not settings.BREVO_API_KEY:
                    raise SMTPException("Configure el servicio de correo transaccional.")
                nombre, correo = parseaddr(mensaje.from_email)
                cuerpo = {
                    "sender": {"name": nombre or "Advance ICI", "email": correo},
                    "subject": mensaje.subject,
                    "textContent": mensaje.body,
                }
                for origen, destino in (("to", "to"), ("cc", "cc"), ("bcc", "bcc")):
                    contactos = getattr(mensaje, origen)
                    if contactos:
                        cuerpo[destino] = [{"email": parseaddr(valor)[1]} for valor in contactos]
                solicitud = Request(
                    "https://api.brevo.com/v3/smtp/email",
                    data=json.dumps(cuerpo).encode("utf-8"),
                    headers={"api-key": settings.BREVO_API_KEY, "Content-Type": "application/json", "Accept": "application/json"},
                    method="POST",
                )
                with urlopen(solicitud, timeout=settings.EMAIL_TIMEOUT) as respuesta:
                    if respuesta.status != 201:
                        raise SMTPException("El proveedor no aceptó el correo transaccional.")
                enviados += 1
            except (HTTPError, URLError, TimeoutError, SMTPException):
                if not self.fail_silently:
                    # No registrar claves, destinatarios ni enlaces de recuperación.
                    raise SMTPException("No se pudo enviar el correo transaccional.") from None
        return enviados
