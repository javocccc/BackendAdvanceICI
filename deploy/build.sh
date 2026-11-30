#!/usr/bin/env sh
set -eu
python -m pip install -r requirements.txt
python manage.py collectstatic --noinput
python manage.py check --deploy --fail-level WARNING
# Aplicar migrate como tarea de lanzamiento, después de respaldar una base existente.
