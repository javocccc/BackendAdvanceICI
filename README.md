# Backend Advance ICI

API Django REST Framework para expedientes, actas, documentos y cuentas.

## Iniciar en Windows con PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py cargar_demo --password 123456
.\.venv\Scripts\python.exe manage.py runserver
```

Si `py` no está disponible, usar `python -m venv .venv`. Si `.venv` ya existe, comenzar en la instalación de dependencias.

Abrir `http://127.0.0.1:8000/api/`. Iniciar sesión en `http://127.0.0.1:8000/api-auth/login/` con usuario `root` y clave `123456`. `cargar_demo` prepara las cuentas y tres expedientes ficticios solo en la base local.

La clave depende del valor de `--password`: `cargar_demo` establece esa clave
para las tres cuentas de demostración, incluso si ya existían en esa base.
No ejecute ese comando sobre una base cuyas contraseñas quiera conservar.
`migrate` no cambia contraseñas. La base `db.sqlite3` y los archivos subidos
están excluidos de Git: publicar el código no reemplaza los usuarios ni las
claves de otra instalación.

## Rutas principales

- `/api/expedientes/`: CRUD, filtros, búsqueda y paginación.
- `/api/actas/`: acta única por expediente, de cualquier formato (no vacía y menor de 10 MB).
- `/api/expedientes/{id}/documentos/`: varios archivos para una ficha.
- `/api/documentos/carga-masiva/`: archivos para distintas fichas.
- `/api/cuentas/`: cuentas y roles.
- `/api/resumen/` y `/api/estado/`: resumen y estado del sistema.





### Actas en cualquier formato

Se puede adjuntar un archivo de cualquier extensión o sin extensión por multipart en
`archivo`. Se conserva el nombre original y la extensión; la ruta física usa un UUID.
Para JSON, envíe `expediente`, `nombre_archivo` y `archivo_base64` (sin prefijo data:).
Si omite `nombre_archivo`, se mantiene `acta.pdf` por compatibilidad con los clientes anteriores.
Los archivos vacíos y los de 10 MB o más se rechazan. Los permisos, la descarga
como adjunto y el límite de un acta por expediente se mantienen.
Ejecute `python manage.py migrate` para ampliar el largo de la ruta del archivo.
El backend Django continúa separado del frontend Firebase/Supabase.
