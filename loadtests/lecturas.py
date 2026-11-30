"""Fabián 3: lectura, búsqueda y resumen, sin contraseñas en los escenarios."""
import itertools
import json
import os
from pathlib import Path
from locust import HttpUser, between, task
from locust.exception import StopUser

_tokens = None


class UsuarioAPI(HttpUser):
    abstract = True
    wait_time = between(0.2, 0.6)

    def on_start(self):
        global _tokens
        if _tokens is None:
            ruta = os.environ.get("LOCUST_TOKENS_FILE")
            if not ruta:
                raise RuntimeError("Configure LOCUST_TOKENS_FILE con el archivo privado de tokens de prueba.")
            cuentas = json.loads(Path(ruta).read_text(encoding="utf-8"))
            if not cuentas:
                raise RuntimeError("No hay cuentas preparadas para la prueba.")
            _tokens = itertools.cycle(cuentas)
        self.client.headers.update({"Authorization": f'Token {next(_tokens)["token"]}'})
        with self.client.get("/api/expedientes/?page=1", name="preparar lectura", catch_response=True) as respuesta:
            if respuesta.status_code != 200 or not respuesta.json().get("results"):
                respuesta.failure("Prepare expedientes y tokens válidos antes de medir.")
                raise StopUser()
            self.expediente_id = respuesta.json()["results"][0]["id"]


class LecturaUser(UsuarioAPI):
    @task(3)
    def listado(self):
        self.client.get("/api/expedientes/?page=1", name="listar expedientes")

    @task(2)
    def ficha(self):
        self.client.get(f"/api/expedientes/{self.expediente_id}/", name="abrir ficha")

    @task(1)
    def resumen(self):
        self.client.get("/api/resumen/", name="resumen")


class BusquedaUser(UsuarioAPI):
    @task
    def buscar_y_filtrar(self):
        self.client.get("/api/expedientes/?search=Camila", name="buscar nombre")
        self.client.get("/api/expedientes/?colegiatura=sin-informar", name="filtrar colegiatura")
