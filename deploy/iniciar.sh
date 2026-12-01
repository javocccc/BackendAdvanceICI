#!/usr/bin/env sh
set -eu
python manage.py migrate --noinput
python manage.py preparar_publico
exec gunicorn advance_ici.wsgi:application --bind "0.0.0.0:${PORT:-8000}" --workers 2 --timeout 120
