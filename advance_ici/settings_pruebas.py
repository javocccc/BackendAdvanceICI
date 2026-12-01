"""Solo para pruebas: hashes rápidos, sin cambiar los hashes del servidor real."""
from .settings import *  # noqa: F403
from django.conf.global_settings import STORAGES as ALMACENAMIENTOS_PREDETERMINADOS

# Las pruebas no requieren collectstatic para renderizar la API navegable.
STORAGES = {
    **globals().get("STORAGES", ALMACENAMIENTOS_PREDETERMINADOS),
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

# Los casos verifican autenticación y permisos, no el costo computacional de PBKDF2.
# Nunca usar DJANGO_SETTINGS_MODULE=advance_ici.settings_pruebas para un despliegue.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
