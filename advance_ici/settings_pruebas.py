"""Solo para pruebas: hashes rápidos, sin cambiar los hashes del servidor real."""
from .settings import *  # noqa: F403

# Los casos verifican autenticación y permisos, no el costo computacional de PBKDF2.
# Nunca usar DJANGO_SETTINGS_MODULE=advance_ici.settings_pruebas para un despliegue.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
