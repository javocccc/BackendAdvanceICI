import os
import secrets
from pathlib import Path
from urllib.parse import unquote, urlsplit
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")  # El entorno del servidor tiene prioridad sobre el archivo local.
DEBUG = os.environ.get("DJANGO_DEBUG", "0") == "1"
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY")
if not SECRET_KEY and not DEBUG:
    raise RuntimeError("Configure DJANGO_SECRET_KEY para ejecutar fuera del entorno local.")
SECRET_KEY = SECRET_KEY or secrets.token_urlsafe(64)

def lista_entorno(nombre, predeterminado=""):
    return [valor.strip() for valor in os.environ.get(nombre, predeterminado).split(",") if valor.strip()]

ALLOWED_HOSTS = lista_entorno("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost" if DEBUG else "")
CORS_ALLOWED_ORIGINS = lista_entorno("DJANGO_CORS_ALLOWED_ORIGINS")
CSRF_TRUSTED_ORIGINS = lista_entorno("DJANGO_CSRF_TRUSTED_ORIGINS")
if not ALLOWED_HOSTS or any("*" in host for host in ALLOWED_HOSTS):
    raise RuntimeError("DJANGO_ALLOWED_HOSTS debe incluir hosts concretos, sin comodines.")
for origin in CORS_ALLOWED_ORIGINS + CSRF_TRUSTED_ORIGINS:
    url = urlsplit(origin)
    if url.scheme not in ("http", "https") or not url.netloc or url.path or url.query or url.fragment or "*" in origin or url.username:
        raise RuntimeError("Los orígenes deben ser esquema://host:puerto, sin ruta ni comodines.")
    if not DEBUG and url.scheme != "https":
        raise RuntimeError("Los orígenes públicos deben usar HTTPS.")
CORS_ALLOW_ALL_ORIGINS = False
CORS_ALLOW_CREDENTIALS = False  # React utiliza Authorization, no cookies entre sitios.
CORS_URLS_REGEX = r"^/api/.*$"

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework.authtoken",
    "corsheaders",
    "django_filters",
    "gestion",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "advance_ici.urls"
# El formulario de acceso de DRF debe volver a la API navegable.
LOGIN_REDIRECT_URL = "/api/"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.debug",
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
WSGI_APPLICATION = "advance_ici.wsgi.application"
if os.environ.get("DB_ENGINE", "mysql") == "mysql":
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": os.environ.get("MYSQL_DATABASE", "advance_ici"),
        "USER": os.environ.get("MYSQL_USER", "advance_ici"),
        "PASSWORD": os.environ.get("MYSQL_PASSWORD", ""),
        "HOST": os.environ.get("MYSQL_HOST", "127.0.0.1"),
        "PORT": os.environ.get("MYSQL_PORT", "3306"),
        "OPTIONS": {"charset": "utf8mb4", "init_command": "SET sql_mode='STRICT_TRANS_TABLES'"},
        "CONN_MAX_AGE": 60,
    }}
    if os.environ.get("MYSQL_SSL_CA"):
        DATABASES["default"]["OPTIONS"]["ssl"] = {"ca": os.environ["MYSQL_SSL_CA"]}
elif os.environ.get("DB_ENGINE") == "postgresql":
    conexion = urlsplit(os.environ.get("DATABASE_URL", ""))
    if conexion.scheme not in ("postgres", "postgresql") or not conexion.hostname or not conexion.path.strip("/"):
        raise RuntimeError("Configure DATABASE_URL para PostgreSQL.")
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": unquote(conexion.path.lstrip("/")),
        "USER": unquote(conexion.username or ""),
        "PASSWORD": unquote(conexion.password or ""),
        "HOST": conexion.hostname,
        "PORT": conexion.port or 5432,
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": {"sslmode": os.environ.get("PGSSLMODE", "require"), "connect_timeout": 10},
    }}
elif os.environ.get("DB_ENGINE") == "sqlite":
    # Alternativa explícita para pruebas rápidas; nunca se cambia de motor por un error.
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}
else:
    raise RuntimeError("DB_ENGINE debe ser mysql, postgresql o sqlite.")
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LANGUAGE_CODE = "es-cl"
TIME_ZONE = "America/Santiago"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = Path(os.environ.get("DJANGO_MEDIA_ROOT", BASE_DIR / "media"))
if os.environ.get("DJANGO_FILE_STORAGE", "filesystem") == "database":
    # En Render gratuito el disco se pierde al reiniciar; las actas persisten en PostgreSQL.
    STORAGES = {
        "default": {"BACKEND": "gestion.storage.AlmacenamientoBaseDatos"},
        "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
    }
# Un archivo de 10 MB codificado en Base64 ocupa cerca de 14 MB en una petición JSON.
DATA_UPLOAD_MAX_MEMORY_SIZE = 15 * 1024 * 1024
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "gestion.token_auth.TokenTemporalAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": int(os.environ.get("DJANGO_PAGE_SIZE", "20")),
    "DEFAULT_THROTTLE_RATES": {"ingreso": "10/min", "recuperacion": "5/hour"},
}

API_TOKEN_HOURS = int(os.environ.get("API_TOKEN_HOURS", "8"))
FRONTEND_URL = os.environ.get("FRONTEND_URL", "")
BREVO_API_KEY = os.environ.get("BREVO_API_KEY", "")
EMAIL_BACKEND = os.environ.get("DJANGO_EMAIL_BACKEND", "gestion.email_backend.BrevoEmailBackend" if BREVO_API_KEY else "django.core.mail.backends.smtp.EmailBackend")
EMAIL_HOST = os.environ.get("EMAIL_HOST", "")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "1") == "1"
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "no-reply@advanceici.local")
PASSWORD_RESET_TIMEOUT = 3600
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_SSL_REDIRECT = not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_HSTS_SECONDS = 31536000 if not DEBUG else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
# Activar solo detrás de un proxy propio que sobrescriba este encabezado.
if os.environ.get("DJANGO_TRUST_PROXY", "0") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
