# Billetera IA

PWA móvil para registrar ingresos y gastos en soles peruanos por texto o dictado. Django 5.2, HTMX y Tailwind CSS vía CDN. Render ejecuta Gunicorn y WhiteNoise, Neon conserva los datos y SQLite queda disponible para pruebas locales.

## 1. Estructura, dependencias y Blueprint

```text
.
├── .env.example
├── .gitattributes
├── .gitignore
├── build.sh
├── manage.py
├── README.md
├── render.yaml
├── requirements.txt
├── billetera/
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── movimientos/
│   ├── __init__.py
│   ├── admin.py
│   ├── forms.py
│   ├── migrations/
│   │   ├── __init__.py
│   │   └── 0001_initial.py
│   ├── models.py
│   ├── services.py
│   ├── tests.py
│   └── views.py
├── pwa/
│   ├── manifest.json
│   └── service-worker.js
├── static/billetera/
│   ├── app.css
│   ├── app.js
│   ├── apple-touch-icon.png
│   ├── icon-192.png
│   ├── icon-512.png
│   ├── icon-maskable.png
│   └── sin-conexion.html
└── templates/
    ├── base.html
    ├── index.html
    ├── login.html
    └── parciales/
        ├── eliminacion_actualizada.html
        ├── icono_mic.html
        ├── movimientos.html
        ├── registro.html
        ├── registro_actualizado.html
        └── totales.html
```

- [`requirements.txt`](requirements.txt) declara las dependencias de la aplicación.
- [`build.sh`](build.sh) instala dependencias, recopila estáticos y aplica la migración inicial y las siguientes. Render lo ejecuta con Bash y Git conserva sus finales LF.
- [`render.yaml`](render.yaml) crea un servicio web gratuito y configura Gunicorn. La comprobación de salud usa `/salud/` sin despertar el cómputo de Neon.

## 2. Configuración y variables

Los archivos completos son [`billetera/settings.py`](billetera/settings.py) y [`.env.example`](.env.example). Las variables del proceso tienen prioridad sobre `.env`.

| Variable | Configuración |
| --- | --- |
| `SECRET_KEY` | Clave de firma de Django. Render la genera. |
| `DEBUG` | `True` en local. El Blueprint establece `False`. |
| `DATABASE_URL` | URL PostgreSQL de Neon en Render. Vacía en local para usar `db.sqlite3`. |
| `GEMINI_API_KEY` | Clave de un proyecto de Google AI Studio. Render la pide al crear el Blueprint. |
| `CRON_TOKEN` | Secreto del resumen semanal. Render lo genera. |
| `ALLOWED_HOSTS` | Opcional. Dominios adicionales separados por comas, sin esquema ni puerto. |
| `CSRF_TRUSTED_ORIGINS` | Opcional. Orígenes adicionales con esquema, separados por comas. |

Se admiten `localhost`, `127.0.0.1` y `[::1]` para desarrollo. En Render, Django toma el dominio concreto `*.onrender.com` de `RENDER_EXTERNAL_HOSTNAME`. Cada despliegue confía en su propio origen HTTPS.

## 3. Modelo, administración y Gemini

Los archivos completos son [`models.py`](movimientos/models.py), [`admin.py`](movimientos/admin.py) y [`services.py`](movimientos/services.py). El modelo almacena importes positivos en PEN. El UUID `solicitud_id` evita registrar dos veces un reenvío del mismo formulario. Las cuentas autorizadas comparten una sola billetera.

`google-genai` solicita respuestas estructuradas y Pydantic valida importe, categoría, descripción y extensión del análisis. Se mantiene el identificador `gemini-2.5-flash` solicitado. Desde el 1 de diciembre de 2026, Google redirige esas llamadas a `gemini-3.5-flash-lite`. Usa un proyecto con acceso al nivel gratuito y ajusta el uso a las cuotas. Google indica que puede usar el contenido del nivel gratuito para mejorar sus productos. [Retirada del modelo](https://aistudio.google.com/docs/deprecations#gemini-2.5-flash-models) · [Precios y nivel gratuito](https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite)

## 4. Vistas y rutas

Los archivos completos son [`movimientos/views.py`](movimientos/views.py) y [`billetera/urls.py`](billetera/urls.py). El panel utiliza la semana de lunes a domingo de `America/Lima`. El endpoint usa una ventana móvil de siete días y devuelve importes exactos como cadenas con dos decimales.

| Método y ruta | Uso |
| --- | --- |
| `GET /` | Panel privado con tarjetas semanales y últimos 15 movimientos. |
| `GET`, `POST /ingresar/` | Inicio de sesión de Django. |
| `POST /salir/` | Cerrar sesión. |
| `POST /movimientos/registrar/` | Interpretar y guardar un movimiento con sesión y CSRF. |
| `POST /movimientos/<id>/eliminar/` | Borrar un movimiento con sesión y CSRF. |
| `GET /api/resumen-semanal/?token=...` | Resumen protegido por token. `analisis` contiene hasta cuatro líneas y `texto` incluye el encabezado, las cifras y el análisis para correo o Telegram. |

## 5. Templates y PWA

Los templates completos están en [`templates/`](templates/). Los parciales de HTMX actualizan el formulario, las tarjetas y la lista según la operación. En caso de que el navegador no admita dictado `es-PE` o se deniegue el permiso, se puede seguir escribiendo.

[`manifest.json`](pwa/manifest.json) y [`service-worker.js`](pwa/service-worker.js) se sirven en la raíz. En Android abre el menú de Chrome y elige **Instalar app** o **Añadir a pantalla de inicio**. En iOS usa **Compartir → Agregar a inicio** en Safari. La instalación y el micrófono requieren un contexto seguro en el celular. El service worker conserva únicamente recursos públicos y muestra una página de estado sin conexión.

## 6. Guía rápida de cinco pasos

### 1. Prueba localmente con SQLite

Desde PowerShell, en la raíz del proyecto, con Python 3.13 instalado:

```powershell
py -3.13 -m venv .venv
$billeteraPython = '.\.venv\Scripts\python.exe'
& $billeteraPython -m pip install -r requirements.txt
Copy-Item .env.example .env
& $billeteraPython -c "import secrets; from dotenv import set_key; set_key('.env', 'SECRET_KEY', secrets.token_urlsafe(64)); set_key('.env', 'CRON_TOKEN', secrets.token_urlsafe(32))"
notepad .env
```

Pega tu `GEMINI_API_KEY` en `.env` y mantén `DATABASE_URL` vacía. Luego ejecuta:

```powershell
& $billeteraPython manage.py migrate
& $billeteraPython manage.py test
& $billeteraPython manage.py createsuperuser
& $billeteraPython manage.py runserver
```

Abre `http://127.0.0.1:8000/`, inicia sesión, registra «Gasté 15 soles en almuerzo» y «Gané 400 de un trabajo extra». Borra un movimiento y verifica el cambio en el saldo. En otra terminal del proyecto, prueba el resumen:

```powershell
$billeteraToken = & .\.venv\Scripts\python.exe -c "from dotenv import dotenv_values; print(dotenv_values('.env')['CRON_TOKEN'])"
curl.exe --get --data-urlencode "token=$billeteraToken" http://127.0.0.1:8000/api/resumen-semanal/
Remove-Variable billeteraToken
```

### 2. Sube el proyecto a GitHub

Crea un repositorio vacío. Sustituye `TU_USUARIO` en el comando del remoto.

```powershell
git init -b main
git add .
git update-index --chmod=+x build.sh
git commit -m "Implementa Billetera IA para Render y Neon"
git remote add origin https://github.com/TU_USUARIO/billetera-ia.git
git push -u origin main
```

`.gitignore` excluye el archivo `.env`, el entorno virtual, SQLite y los estáticos recopilados.

### 3. Crea PostgreSQL en Neon

En la consola de Neon, crea un proyecto en el plan **Free**. Abre **Connect**, elige la base y el rol de la aplicación y copia la URL de conexión **Direct** con `sslmode=require`. El tamaño del servicio y sus conexiones de corta duración permiten usar la conexión directa para las migraciones y el uso normal. [Planes de Neon](https://neon.com/docs/introduction/plans) · [Conectar la aplicación](https://neon.com/docs/connect/connect-from-any-app)

### 4. Conecta el Blueprint de Render

En Render, elige **New → Blueprint**, conecta el repositorio de GitHub y selecciona `main`. En el formulario inicial pega la URL de Neon en `DATABASE_URL` y la clave de Google AI Studio en `GEMINI_API_KEY`. `SECRET_KEY` y `CRON_TOKEN` se generan automáticamente. Aplica el Blueprint y espera a que el servicio quede activo. El plan Free puede tardar en responder tras un periodo de inactividad. [Blueprints](https://render.com/docs/infrastructure-as-code) · [Plan gratuito de Render](https://render.com/docs/free)

### 5. Crea el superusuario en Neon y verifica el despliegue

Con el servicio ya activo, ejecuta `createsuperuser` desde tu PC apuntando temporalmente a la misma URL de Neon. Render Free carece de Shell web. La contraseña se solicita de forma interactiva y el usuario queda en PostgreSQL.

```powershell
$env:DATABASE_URL = [System.Net.NetworkCredential]::new('', (Read-Host 'Pega la URL de Neon' -AsSecureString)).Password
try {
    & .\.venv\Scripts\python.exe manage.py createsuperuser
} finally {
    Remove-Item Env:DATABASE_URL
}
```

Abre la URL HTTPS de Render e inicia sesión con ese usuario. Prueba el registro y la instalación en el celular. Para integrar el resumen, copia `CRON_TOKEN` desde **Environment** en Render y prueba con `curl --get --data-urlencode "token=$CRON_TOKEN" https://TU-SERVICIO.onrender.com/api/resumen-semanal/` desde un entorno que tenga la variable. Mantén el token en los secretos del cliente que haga la llamada.
