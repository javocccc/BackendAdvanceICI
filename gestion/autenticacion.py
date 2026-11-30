"""Sesión para React: nunca enviamos hashes ni guardamos contraseñas en el cliente."""
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView


def sesion(usuario):
    perfil = usuario.perfil
    return {"id": str(usuario.pk), "email": usuario.email, "nombre": perfil.nombre,
            "rol": perfil.rol, "expedienteId": str(perfil.expediente_id) if perfil.expediente_id else None}


class IngresoView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "ingreso"

    def get_authenticate_header(self, request):
        return "Token"

    def post(self, request):
        correo = str(request.data.get("email", "")).strip().lower()
        clave = request.data.get("password", "")
        if not isinstance(clave, str) or not correo or len(correo) > 254:
            raise ValidationError("Ingrese su correo y contraseña.")
        candidatos = get_user_model().objects.filter(email__iexact=correo)
        cuenta = candidatos.first() if candidatos.count() == 1 else None
        usuario = authenticate(request, username=cuenta.username if cuenta else correo, password=clave)
        if not usuario or not usuario.is_active or not getattr(usuario, "perfil", None) or not usuario.perfil.activo:
            raise AuthenticationFailed("Correo o contraseña incorrectos.")
        with transaction.atomic():
            # Una sola sesión API por cuenta; un nuevo ingreso revoca el token anterior.
            get_user_model().objects.select_for_update().get(pk=usuario.pk)
            Token.objects.filter(user=usuario).delete()
            token = Token.objects.create(user=usuario)
        return Response({"token": token.key, "usuario": sesion(usuario)})


class SesionView(APIView):
    def get(self, request):
        return Response(sesion(request.user))


class SalidaView(APIView):
    def post(self, request):
        Token.objects.filter(user=request.user).delete()
        return Response(status=204)


class RecuperarClaveView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "recuperacion"

    def post(self, request):
        from rest_framework import serializers
        correo = serializers.EmailField().run_validation(request.data.get("email"))
        for usuario in get_user_model().objects.filter(email__iexact=correo, is_active=True, perfil__activo=True):
            if usuario.has_usable_password():
                if not settings.FRONTEND_URL:
                    raise ValidationError("El servicio de recuperación no está configurado.")
                parametros = urlencode({"page": "restablecer-clave", "uid": urlsafe_base64_encode(force_bytes(usuario.pk)),
                                        "token": default_token_generator.make_token(usuario)})
                enlace = settings.FRONTEND_URL + ("&" if "?" in settings.FRONTEND_URL else "?") + parametros
                send_mail("Restablecer contraseña Advance ICI", f"Este enlace vence en una hora:\n{enlace}",
                          settings.DEFAULT_FROM_EMAIL, [usuario.email])
        return Response({"detalle": "Si la cuenta existe, recibirá instrucciones."})


class RestablecerClaveView(RecuperarClaveView):
    def post(self, request):
        try:
            uid = urlsafe_base64_decode(str(request.data.get("uid", ""))).decode()
            usuario = get_user_model().objects.get(pk=uid, is_active=True, perfil__activo=True)
        except (ValueError, UnicodeDecodeError, OverflowError, get_user_model().DoesNotExist):
            raise ValidationError("Enlace inválido o vencido.")
        with transaction.atomic():
            usuario = get_user_model().objects.select_for_update().get(pk=usuario.pk)
            if not default_token_generator.check_token(usuario, str(request.data.get("token", ""))):
                raise ValidationError("Enlace inválido o vencido.")
            clave = request.data.get("password")
            if not isinstance(clave, str):
                raise ValidationError("Ingrese la nueva contraseña.")
            try:
                validate_password(clave, usuario)
            except DjangoValidationError as error:
                raise ValidationError({"password": error.messages}) from error
            usuario.set_password(clave)
            usuario.save(update_fields=["password"])
            Token.objects.filter(user=usuario).delete()
        return Response({"detalle": "Contraseña actualizada. Inicie sesión."})
