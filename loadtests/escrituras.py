"""Fabián 4: cada usuario modifica y elimina solamente su expediente temporal."""
import random
from locust import task
from locust.exception import StopUser
from lecturas import UsuarioAPI


def rut_temporal():
    numero = str(random.randrange(30000000, 90000000))
    total = sum(int(digito) * (2 + indice % 6) for indice, digito in enumerate(reversed(numero)))
    valor = 11 - total % 11
    # EVA2 acepta puntos y guion completos, o cuerpo y dígito juntos sin signos.
    return f'{numero}{"K" if valor == 10 else "0" if valor == 11 else valor}'


class EscrituraUser(UsuarioAPI):
    abstract = False

    def on_start(self):
        super().on_start()
        self.temporal_id = None
        self.acta_id = None
        self.estado = "sin-informar"
        respuesta = self.client.post("/api/expedientes/", json={
            "nombre": "Ensayo Temporal", "rut": rut_temporal(), "anio_egreso": 2026,
            "semestre_egreso": 1, "fecha_examen": "2026-11-29", "nota_examen": "6.0",
            "profesor_guia": "Ana Torres", "informante_1": "Juan Soto", "informante_2": "Paula Rojas",
        }, name="crear expediente temporal")
        if respuesta.status_code != 201:
            raise StopUser()
        self.temporal_id = respuesta.json()["id"]

    @task
    def editar_y_cambiar_estado(self):
        self.client.patch(f"/api/expedientes/{self.temporal_id}/", json={"nombre": "Ensayo Actualizado"}, name="editar expediente")
        self.estado = "al-dia" if self.estado != "al-dia" else "no-al-dia"
        self.client.post(f"/api/expedientes/{self.temporal_id}/colegiatura/", json={"estado_nuevo": self.estado, "observacion": "Ensayo de carga"}, name="cambiar colegiatura")

    def on_stop(self):
        if getattr(self, "acta_id", None):
            self.client.delete(f"/api/actas/{self.acta_id}/", name="limpiar acta temporal")
        if getattr(self, "temporal_id", None):
            self.client.delete(f"/api/expedientes/{self.temporal_id}/", name="limpiar expediente temporal")


class ArchivosUser(EscrituraUser):
    @task
    def ciclo_archivo(self):
        datos = {"expediente": str(self.temporal_id)}
        contenido = {"archivo": ("ensayo.txt", b"archivo de ensayo\n" * 1024, "text/plain")}
        if self.acta_id:
            respuesta = self.client.patch(f"/api/actas/{self.acta_id}/", data=datos, files=contenido, name="reemplazar acta")
        else:
            respuesta = self.client.post("/api/actas/", data=datos, files=contenido, name="subir acta")
        if respuesta.status_code in (200, 201):
            self.acta_id = respuesta.json()["id"]
            self.client.get(f"/api/actas/{self.acta_id}/descargar/", name="descargar acta")
