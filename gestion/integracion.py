"""Campos de lectura para conectar el contrato de EVA2 con la interfaz de EVA1."""
from rest_framework import serializers
from .models import Acta, CambioColegiatura, RegistroAuditoria


class ActaResumenSerializer(serializers.ModelSerializer):
    class Meta:
        model = Acta
        fields = ["id", "nombre_original", "fecha_carga"]


class CambioResumenSerializer(serializers.ModelSerializer):
    usuario = serializers.CharField(source="usuario.username", read_only=True)

    class Meta:
        model = CambioColegiatura
        fields = ["estado_anterior", "estado_nuevo", "fecha", "usuario", "observacion"]


class ConsultaSerializer(serializers.ModelSerializer):
    usuario = serializers.CharField(source="usuario.email", read_only=True)
    usuario_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = RegistroAuditoria
        fields = ["id", "usuario", "usuario_id", "expediente", "fecha", "accion"]
