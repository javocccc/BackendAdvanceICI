"""Prepara usuarios aislados para ensayos de Locust, solo en desarrollo."""
import json
from pathlib import Path
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from rest_framework.authtoken.models import Token


class Command(BaseCommand):
    help = "Crea usuarios de carga sin contraseña utilizable y guarda sus tokens en un archivo privado."

    def add_arguments(self, parser):
        parser.add_argument("--usuarios", type=int, default=20)
        parser.add_argument("--salida", default="loadtests/results/tokens.json")

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Prepare carga en una base de ensayo con DEBUG=1, nunca en producción.")
        if not 1 <= options["usuarios"] <= 100:
            raise CommandError("Indique entre 1 y 100 usuarios.")
        datos = []
        for indice in range(options["usuarios"]):
            nombre = f"ensayo-carga-{indice}@example.invalid"
            usuario, creado = get_user_model().objects.get_or_create(username=nombre, defaults={"email": nombre})
            if creado:
                usuario.set_unusable_password()
                usuario.save(update_fields=["password"])
                usuario.perfil.rol = "administrador"
                usuario.perfil.nombre = "Ensayo de carga"
                usuario.perfil.save()
            elif usuario.has_usable_password() or usuario.email != nombre:
                raise CommandError("La cuenta coincide con un usuario existente; no se modificó.")
            Token.objects.filter(user=usuario).delete()
            token = Token.objects.create(user=usuario)
            datos.append({"usuario": nombre, "token": token.key})
        ruta = Path(options["salida"])
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps(datos), encoding="utf-8")
        self.stdout.write(f"Preparados {len(datos)} usuarios. Archivo privado: {ruta}. No subir a Git.")
