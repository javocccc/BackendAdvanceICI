"""Almacenamiento privado para servicios con disco efímero."""
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.urls import reverse
from django.utils.deconstruct import deconstructible

from .models import Acta, ArchivoPersistente, DocumentoExpediente


@deconstructible
class AlmacenamientoBaseDatos(Storage):
    def _open(self, name, mode="rb"):
        if mode not in ("r", "rb"):
            raise ValueError("Los archivos se modifican mediante Storage.save().")
        try:
            archivo = ArchivoPersistente.objects.only("contenido").get(nombre=name)
        except ArchivoPersistente.DoesNotExist:
            raise FileNotFoundError(name) from None
        return ContentFile(bytes(archivo.contenido), name=name)

    def _save(self, name, content):
        contenido = content.read()
        ArchivoPersistente.objects.create(nombre=name, contenido=contenido, tamano=len(contenido))
        return name

    def exists(self, name):
        return ArchivoPersistente.objects.filter(nombre=name).exists()

    def delete(self, name):
        ArchivoPersistente.objects.filter(nombre=name).delete()

    def size(self, name):
        try:
            return ArchivoPersistente.objects.values_list("tamano", flat=True).get(nombre=name)
        except ArchivoPersistente.DoesNotExist:
            raise FileNotFoundError(name) from None

    def url(self, name):
        # Solo entrega rutas de la API que comprueba sesión y permisos de expediente.
        acta = Acta.objects.filter(archivo=name).values_list("pk", flat=True).first()
        if acta is not None:
            return reverse("acta-descargar", args=[acta])
        documento = DocumentoExpediente.objects.filter(archivo=name).values_list("pk", flat=True).first()
        if documento is not None:
            return reverse("documento-descargar", args=[documento])
        raise ValueError("El archivo no tiene una descarga autorizada asociada.")
