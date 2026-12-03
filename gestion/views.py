from django.db import transaction
from django.db.models import Count, Q
from django.http import FileResponse
from django.utils import timezone
from rest_framework import filters, generics, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ParseError, PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import SAFE_METHODS
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend

from .documentos import MAX_ARCHIVOS, validar_documento
from .integracion import ConsultaSerializer
from .formato_raw import (
    ActaBrowsableAPIRenderer, AdjuntosMultiPartParser, CargaMasivaBrowsableAPIRenderer,
    JSONActaParser, JSONCargaMasivaParser, JSONColegiaturaParser, JSONExpedienteParser,
)
from .models import Acta, CambioColegiatura, DocumentoExpediente, Expediente, PerfilUsuario, RegistroAuditoria
from .permissions import PermisoActa, PermisoExpediente
from .serializers import (
    ActaSerializer, CambioColegiaturaSerializer, CargaDocumentosExpedienteSerializer,
    CargaDocumentosSerializer, CargaMasivaJsonSerializer,
    DocumentoExpedienteSerializer, ExpedienteSerializer,
    NuevoEstadoColegiaturaSerializer, PerfilUsuarioSerializer, RegistroAuditoriaSerializer,
)

class ActaMultiPartParser(MultiPartParser):
    def parse(self, stream, media_type=None, parser_context=None):
        try:
            return super().parse(stream, media_type=media_type, parser_context=parser_context)
        except ParseError as error:
            if "boundary" in str(error).lower():
                raise ParseError(
                    "El cuerpo multipart/form-data no tiene un separador válido. "
                    "Para cargar un acta, use el formulario y adjunte un archivo; "
                    "no pegue JSON en Raw data con este media type."
                ) from error
            raise


class ConsultasView(generics.GenericAPIView):
    def get_permissions(self):
        from .cuentas import EsAdministradorActivo
        return [EsAdministradorActivo()]

    def get(self, request):
        registros = RegistroAuditoria.objects.filter(accion="consulta").select_related("usuario").order_by("-fecha")[:100]
        return Response(ConsultaSerializer(registros, many=True).data)


class ActaViewSet(viewsets.ModelViewSet):
    serializer_class = ActaSerializer
    permission_classes = [PermisoActa]
    parser_classes = [JSONActaParser, ActaMultiPartParser, FormParser]
    renderer_classes = [JSONRenderer, ActaBrowsableAPIRenderer]
    filterset_fields = ["expediente"]

    def get_queryset(self):
        perfil = getattr(self.request.user, "perfil", None)
        if not perfil or not perfil.activo:
            return Acta.objects.none()
        if perfil.rol == PerfilUsuario.Rol.ESTUDIANTE:
            return Acta.objects.filter(expediente_id=perfil.expediente_id).order_by("-fecha_carga", "-id") if perfil.expediente_id else Acta.objects.none()
        return Acta.objects.all().order_by("-fecha_carga", "-id")

    def perform_create(self, serializer):
        acta = serializer.save(cargada_por=self.request.user)
        RegistroAuditoria.objects.create(
            expediente=acta.expediente, usuario=self.request.user, accion="acta", detalles="Acta cargada"
        )

    def perform_update(self, serializer):
        anterior = self.get_object().archivo
        acta = serializer.save()
        if anterior.name != acta.archivo.name:
            anterior.delete(save=False)
        RegistroAuditoria.objects.create(
            expediente=acta.expediente, usuario=self.request.user, accion="acta", detalles="Acta actualizada"
        )

    def perform_destroy(self, instance):
        archivo = instance.archivo
        expediente = instance.expediente
        instance.delete()
        archivo.delete(save=False)
        RegistroAuditoria.objects.create(
            expediente=expediente, usuario=self.request.user, accion="acta", detalles="Acta eliminada"
        )

    @action(detail=True, methods=["get"], url_path="descargar")
    def descargar(self, request, pk=None):
        acta = self.get_object()
        return FileResponse(acta.archivo.open("rb"), as_attachment=True, filename=acta.nombre_original)
    
class ExpedienteViewSet(viewsets.ModelViewSet):
    serializer_class = ExpedienteSerializer
    permission_classes = [PermisoExpediente]
    parser_classes = [JSONExpedienteParser, FormParser, MultiPartParser]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["colegiatura", "anio_egreso", "semestre_egreso"]
    search_fields = ["nombre", "rut", "profesor_guia"]
    ordering_fields = ["fecha_creacion", "fecha_examen", "nombre", "rut"]

    def get_queryset(self):
        perfil = getattr(self.request.user, "perfil", None)
        if not perfil or not perfil.activo:
            return Expediente.objects.none()
        if perfil.rol == PerfilUsuario.Rol.ESTUDIANTE:
            return Expediente.objects.filter(pk=perfil.expediente_id) if perfil.expediente_id else Expediente.objects.none()
        return Expediente.objects.select_related("acta", "creado_por", "perfil_estudiante").prefetch_related("historial_colegiatura__usuario")

    def perform_create(self, serializer):
        expediente = serializer.save(creado_por=self.request.user)
        RegistroAuditoria.objects.create(
            expediente=expediente, usuario=self.request.user, accion="creacion", detalles="Expediente creado"
        )

    def perform_update(self, serializer):
        # La colegiatura usa su propia acción para conservar historial y permisos.
        if "colegiatura" in serializer.validated_data or "fecha_colegiatura" in serializer.validated_data:
            raise ValidationError("Use la acción colegiatura para cambiar ese estado.")
        expediente = serializer.save()
        RegistroAuditoria.objects.create(
            expediente=expediente, usuario=self.request.user, accion="edicion", detalles="Expediente editado"
        )

    @action(
        detail=True, methods=["post"], url_path="colegiatura",
        serializer_class=NuevoEstadoColegiaturaSerializer,
        parser_classes=[JSONColegiaturaParser, FormParser, MultiPartParser],
    )
    def cambiar_colegiatura(self, request, pk=None):
        if request.user.perfil.rol != PerfilUsuario.Rol.ADMINISTRADOR:
            raise PermissionDenied("Solo Administración puede cambiar la colegiatura.")
        datos = self.get_serializer(data=request.data)
        datos.is_valid(raise_exception=True)
        with transaction.atomic():
            expediente = Expediente.objects.select_for_update().get(pk=self.get_object().pk)
            anterior = expediente.colegiatura
            nuevo = datos.validated_data["estado_nuevo"]
            if anterior == nuevo:
                raise ValidationError({"estado_nuevo": "El estado nuevo debe ser distinto del actual."})
            expediente.colegiatura = nuevo
            expediente.fecha_colegiatura = timezone.localdate()
            expediente.save(update_fields=["colegiatura", "fecha_colegiatura", "fecha_actualizacion"])
            cambio = CambioColegiatura.objects.create(
                expediente=expediente, estado_anterior=anterior, estado_nuevo=nuevo,
                usuario=request.user, observacion=datos.validated_data.get("observacion", ""),
            )
            RegistroAuditoria.objects.create(
                expediente=expediente, usuario=request.user, accion="colegiatura",
                detalles=f"{anterior} → {nuevo}",
            )
        return Response(CambioColegiaturaSerializer(cambio).data)

    @action(detail=True, methods=["get"], url_path="historial-colegiatura")
    def historial_colegiatura(self, request, pk=None):
        expediente = self.get_object()
        return Response(CambioColegiaturaSerializer(expediente.historial_colegiatura.all(), many=True).data)

    @action(detail=True, methods=["get"], url_path="auditoria")
    def auditoria(self, request, pk=None):
        expediente = self.get_object()
        if request.user.perfil.rol == PerfilUsuario.Rol.ESTUDIANTE:
            raise PermissionDenied("El historial de auditoría es interno.")
        return Response(RegistroAuditoriaSerializer(expediente.auditoria.all(), many=True).data)

    @action(detail=True, methods=["post"], url_path="consulta")
    def registrar_consulta(self, request, pk=None):
        expediente = self.get_object()
        RegistroAuditoria.objects.create(expediente=expediente, usuario=request.user,
                                        accion="consulta", detalles="Consulta de expediente")
        return Response(status=204)

    @action(
        detail=True, methods=["get", "post"], url_path="documentos",
        parser_classes=[AdjuntosMultiPartParser, FormParser],
        serializer_class=CargaDocumentosExpedienteSerializer,
    )
    def documentos(self, request, pk=None):
        expediente = self.get_object()
        if request.method == "GET":
            return Response(DocumentoExpedienteSerializer(
                expediente.documentos.all(), many=True, context={"request": request}
            ).data)
        return cargar_documentos(request, [expediente] * len(request.FILES.getlist("archivos")),
                               claves_permitidas={"archivos"})


class PerfilActualView(generics.RetrieveAPIView):
    serializer_class = PerfilUsuarioSerializer

    def get_object(self):
        perfil = self.request.user.perfil
        if not perfil.activo:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("La cuenta está desactivada.")
        return perfil



class ResumenView(generics.GenericAPIView):
    permission_classes = [PermisoExpediente]

    def get(self, request):
        if request.user.perfil.rol == PerfilUsuario.Rol.ESTUDIANTE:
            raise PermissionDenied("El resumen es para el personal del sistema.")
        datos = Expediente.objects.aggregate(
            total=Count("id"),
            pendientes_colegiatura=Count("id", filter=Q(colegiatura__in=["no-al-dia", "sin-informar"])),
            pendientes_acta=Count("id", filter=Q(acta__isnull=True)),
        )
        return Response(datos)


def cargar_documentos(request, expedientes, *, claves_permitidas, archivos=None):
    if archivos is None:
        archivos = request.FILES.getlist("archivos")
    # La API navegable agrega este campo oculto para la protección CSRF.
    extras = set(request.data) - claves_permitidas - {"csrfmiddlewaretoken"}
    if extras:
        raise ValidationError({campo: "Campo no admitido." for campo in sorted(extras)})
    if not 1 <= len(archivos) <= MAX_ARCHIVOS:
        raise ValidationError({"archivos": f"Envíe entre 1 y {MAX_ARCHIVOS} archivos."})
    if len(expedientes) != len(archivos):
        raise ValidationError({"expedientes": "Debe indicar un expediente por cada archivo."})

    # Validar el lote completo evita guardados parciales por entradas incorrectas.
    datos = [validar_documento(archivo) for archivo in archivos]
    creados = []
    archivos_guardados = []
    try:
        with transaction.atomic():
            for archivo, expediente, (nombre, tipo) in zip(archivos, expedientes, datos):
                documento = DocumentoExpediente(
                    expediente=expediente, nombre_original=nombre,
                    tipo=tipo, tamano=archivo.size, cargado_por=request.user,
                )
                documento.archivo.save(nombre, archivo, save=False)
                archivos_guardados.append((documento.archivo.storage, documento.archivo.name))
                documento.save()
                creados.append(documento)
                RegistroAuditoria.objects.create(
                    expediente=expediente, usuario=request.user, accion="documento",
                    detalles=f"Archivo cargado: {nombre}",
                )
    except Exception:
        # La reversión de SQLite no borra archivos ya escritos en disco.
        for almacenamiento, nombre in archivos_guardados:
            almacenamiento.delete(nombre)
        raise
    return Response(DocumentoExpedienteSerializer(
        creados, many=True, context={"request": request}
    ).data, status=status.HTTP_201_CREATED)


class DocumentoExpedienteViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet
):
    serializer_class = DocumentoExpedienteSerializer
    permission_classes = [PermisoActa]
    parser_classes = [AdjuntosMultiPartParser, FormParser]
    filterset_fields = ["expediente", "tipo"]

    def get_queryset(self):
        perfil = getattr(self.request.user, "perfil", None)
        if not perfil or not perfil.activo:
            return DocumentoExpediente.objects.none()
        if perfil.rol == PerfilUsuario.Rol.ESTUDIANTE:
            return DocumentoExpediente.objects.filter(expediente_id=perfil.expediente_id)
        return DocumentoExpediente.objects.all()

    @action(
        detail=False, methods=["get", "post"], url_path="carga-masiva",
        serializer_class=CargaDocumentosSerializer,
        parser_classes=[JSONCargaMasivaParser, AdjuntosMultiPartParser, FormParser],
        renderer_classes=[JSONRenderer, CargaMasivaBrowsableAPIRenderer],
    )
    def carga_masiva(self, request):
        if request.method == "GET":
            return Response({"archivos": [], "expedientes": ""})
        if request.content_type.split(";", 1)[0].lower() == "application/json":
            datos = CargaMasivaJsonSerializer(data=request.data, context={"request": request})
            datos.is_valid(raise_exception=True)
            items = datos.validated_data["archivos"]
            return cargar_documentos(
                request, [item["expediente"] for item in items],
                archivos=[item["archivo"] for item in items], claves_permitidas={"archivos"},
            )
        archivos = request.FILES.getlist("archivos")
        ids = request.data.getlist("expedientes")
        # El formulario navegable envía "1,2"; otros clientes repiten la clave.
        if len(ids) == 1 and "," in ids[0]:
            ids = [valor.strip() for valor in ids[0].split(",")]
        if len(ids) != len(archivos):
            raise ValidationError({"expedientes": "Repita el identificador del expediente por cada archivo."})
        if any(not valor.isdecimal() or int(valor) < 1 for valor in ids):
            raise ValidationError({"expedientes": "Cada identificador debe ser un entero positivo."})
        encontrados = Expediente.objects.in_bulk(int(valor) for valor in ids)
        faltantes = sorted(set(map(int, ids)) - set(encontrados))
        if faltantes:
            lista = ", ".join(map(str, faltantes))
            raise ValidationError({"expedientes": f"No existen expedientes con los ID: {lista}."})
        destinos = [encontrados[int(valor)] for valor in ids]
        return cargar_documentos(request, destinos, claves_permitidas={"archivos", "expedientes"})

    def perform_destroy(self, instance):
        archivo = instance.archivo
        expediente = instance.expediente
        nombre = instance.nombre_original
        instance.delete()
        archivo.delete(save=False)
        RegistroAuditoria.objects.create(
            expediente=expediente, usuario=self.request.user, accion="documento",
            detalles=f"Archivo eliminado: {nombre}",
        )

    @action(detail=True, methods=["get"], url_path="descargar")
    def descargar(self, request, pk=None):
        documento = self.get_object()
        return FileResponse(documento.archivo.open("rb"), as_attachment=True,
                            filename=documento.nombre_original)
