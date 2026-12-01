from django.core.files.base import ContentFile
from django.test import TestCase

from .models import ArchivoPersistente
from .storage import AlmacenamientoBaseDatos


class ArchivosPersistentesTests(TestCase):
    def test_archivo_se_recupera_desde_otra_instancia_sin_disco_local(self):
        nombre = AlmacenamientoBaseDatos().save("actas/prueba.txt", ContentFile(b"acta persistente"))
        nuevo_almacenamiento = AlmacenamientoBaseDatos()
        with nuevo_almacenamiento.open(nombre) as archivo:
            self.assertEqual(archivo.read(), b"acta persistente")
        self.assertEqual(nuevo_almacenamiento.size(nombre), 16)
        self.assertTrue(ArchivoPersistente.objects.filter(nombre=nombre).exists())
        nuevo_almacenamiento.delete(nombre)
        self.assertFalse(nuevo_almacenamiento.exists(nombre))
        with self.assertRaises(FileNotFoundError):
            nuevo_almacenamiento.open(nombre)

    def test_nombre_repetido_no_sobrescribe_y_archivo_sin_ficha_no_expone_url(self):
        almacenamiento = AlmacenamientoBaseDatos()
        primero = almacenamiento.save("actas/repetido.txt", ContentFile(b"original"))
        segundo = almacenamiento.save("actas/repetido.txt", ContentFile(b"nuevo"))
        self.assertNotEqual(primero, segundo)
        with almacenamiento.open(primero) as archivo:
            self.assertEqual(archivo.read(), b"original")
        with self.assertRaises(ValueError):
            almacenamiento.url(primero)
