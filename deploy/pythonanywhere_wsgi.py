"""Copiar en la configuración WSGI del alojamiento y ajustar la ruta absoluta."""
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

proyecto = Path(os.environ["ADVANCE_ICI_PROJECT_DIR"])
sys.path.insert(0, str(proyecto))
load_dotenv(proyecto / ".env")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "advance_ici.settings")
from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()
