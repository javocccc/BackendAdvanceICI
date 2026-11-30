from datetime import timedelta
from django.conf import settings
from django.utils import timezone
from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import AuthenticationFailed


class TokenTemporalAuthentication(TokenAuthentication):
    """Rechaza tokens vencidos y cuentas desactivadas en cada petición."""
    def authenticate_credentials(self, key):
        usuario, token = super().authenticate_credentials(key)
        perfil = getattr(usuario, "perfil", None)
        if not perfil or not perfil.activo:
            raise AuthenticationFailed("La cuenta está desactivada.")
        if token.created + timedelta(hours=settings.API_TOKEN_HOURS) <= timezone.now():
            token.delete()
            raise AuthenticationFailed("La sesión venció. Vuelva a ingresar.")
        return usuario, token
