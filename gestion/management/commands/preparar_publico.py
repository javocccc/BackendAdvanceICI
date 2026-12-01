"""Crea la cuenta inicial sin contraseñas en el repositorio ni en argumentos."""
import os

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Crea una cuenta administradora inicial desde variables privadas; conserva cuentas existentes."

    def handle(self, *args, **options):
        usuarios = get_user_model()
        # Una edición del correo o contraseña no debe recrear el administrador inicial.
        if usuarios.objects.filter(is_superuser=True).exists():
            return
        email = os.environ.get("INITIAL_ADMIN_EMAIL", "").strip().lower()
        password = os.environ.get("INITIAL_ADMIN_PASSWORD", "")
        if not email or not password:
            if get_user_model().objects.filter(is_superuser=True).exists():
                return
            raise CommandError("Configure INITIAL_ADMIN_EMAIL e INITIAL_ADMIN_PASSWORD en el alojamiento.")
        if usuarios.objects.filter(email__iexact=email).exists():
            return
        usuario = usuarios(username=email, email=email, is_superuser=True, is_staff=True)
        validate_password(password, user=usuario)
        usuario.set_password(password)
        usuario.save()
        self.stdout.write(self.style.SUCCESS("Cuenta administradora inicial creada."))
