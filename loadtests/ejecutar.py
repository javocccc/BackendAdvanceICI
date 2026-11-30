"""Ejecuta cinco escenarios y guarda datos reales. No realiza cambios en servicios ajenos."""
import argparse
import csv
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit


ESCENARIOS = [
    ("lectura_base", "LecturaUser", 1),
    ("lectura_concurrente", "LecturaUser", 5),
    ("busqueda_filtros", "BusquedaUser", 10),
    ("escritura_colegiatura", "EscrituraUser", 3),
    ("archivos", "ArchivosUser", 2),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", required=True)
    parser.add_argument("--segundos", type=int, default=60)
    parser.add_argument("--escenario", choices=[item[0] for item in ESCENARIOS])
    parser.add_argument("--autorizar-host-publico", action="store_true")
    opciones = parser.parse_args()
    destino = urlsplit(opciones.host)
    if destino.scheme not in ("http", "https") or not destino.hostname or destino.path not in ("", "/"):
        parser.error("Use el origen del backend, sin /api.")
    if destino.hostname not in ("127.0.0.1", "localhost") and not opciones.autorizar_host_publico:
        parser.error("Un host público requiere autorización del alojamiento y --autorizar-host-publico.")
    if not 10 <= opciones.segundos <= 3600:
        parser.error("La duración debe estar entre 10 y 3600 segundos.")
    if not os.environ.get("LOCUST_TOKENS_FILE"):
        parser.error("Configure LOCUST_TOKENS_FILE sin pegar los tokens en comandos ni en Git.")
    raiz = Path(__file__).resolve().parent
    carpeta = raiz / "results" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    carpeta.mkdir(parents=True)
    resultados = []
    for nombre, clase, usuarios in ESCENARIOS:
        if opciones.escenario and nombre != opciones.escenario:
            continue
        prefijo = carpeta / nombre
        comando = [sys.executable, "-m", "locust", "-f", str(raiz / "locustfile.py"), clase,
                   "--headless", "--host", opciones.host, "-u", str(usuarios), "-r", str(usuarios),
                   "-t", f"{opciones.segundos}s", "--stop-timeout", "10", "--csv", str(prefijo),
                   "--html", str(prefijo) + ".html", "--only-summary"]
        with Path(str(prefijo) + ".log").open("w", encoding="utf-8") as registro:
            proceso = subprocess.run(comando, cwd=raiz, stdout=registro, stderr=subprocess.STDOUT)
        archivo = Path(str(prefijo) + "_stats.csv")
        if not archivo.exists():
            raise RuntimeError(f"No se generaron métricas para {nombre}. Revise {prefijo}.log")
        with archivo.open(encoding="utf-8") as entrada:
            total = next(fila for fila in csv.DictReader(entrada) if fila["Name"] == "Aggregated")
        cantidad = int(total["Request Count"])
        fallos = int(total["Failure Count"])
        resultados.append({"escenario": nombre, "clase": clase, "usuarios": usuarios,
                           "segundos_configurados": opciones.segundos, "solicitudes": cantidad, "fallos": fallos,
                           "error_porcentaje": round(100 * fallos / cantidad, 2) if cantidad else None,
                           "respuesta_media_ms": round(float(total["Average Response Time"]), 2),
                           "p95_ms": total["95%"], "solicitudes_segundo": total["Requests/s"], "salida": proceso.returncode})
        print(json.dumps(resultados[-1], ensure_ascii=False))
    (carpeta / "resumen.json").write_text(json.dumps({"host": opciones.host, "entorno": "Registrar equipo, motor y versión del servidor junto a este archivo", "escenarios": resultados}, indent=2), encoding="utf-8")
    if any(item["salida"] or not item["solicitudes"] or item["fallos"] for item in resultados):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
