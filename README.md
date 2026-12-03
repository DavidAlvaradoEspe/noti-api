# Noti API

API de notificaciones con FastAPI, SQLAlchemy asíncrono (`asyncpg`) y PostgreSQL.
Los proveedores de email, SMS y push son simulados.

## Inicio rápido con Docker Compose

`compose.yaml` orquesta el entorno local en tres pasos: primero levanta el
servicio `db` (PostgreSQL 17 con volumen persistente `postgres-data`), luego el
servicio one-shot `migrate` aplica las migraciones de Alembic y, solo si termina
con éxito, arranca `api` con el mismo comando de producción (Uvicorn).

1. Crea tu archivo `.env` a partir de `.env.example` y define `SECRET_KEY`,
   `POSTGRES_PASSWORD` y `DATABASE_URL`:

   ```powershell
   Copy-Item .env.example .env
   ```

   Puedes generar una clave aleatoria con:

   ```powershell
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

2. Construye e inicia los servicios desde la raíz del repositorio:

   ```sh
   docker compose up --build
   ```

Abre [la documentación interactiva](http://localhost:8000/docs).

Si el puerto 8000 está ocupado, puedes elegir otro desde PowerShell:

```powershell
$env:API_HOST_PORT = "9000"
docker compose up --build
```

En ese caso, abre [la documentación en el puerto 9000](http://localhost:9000/docs).
Ejecuta `docker compose down` para detener los servicios y conservar los datos de
PostgreSQL en el volumen `postgres-data`.

## Imagen de despliegue

El `Dockerfile` multi-stage (`builder` → `runtime`) construye únicamente la
imagen desplegable de la API (sin `uv`, sin pruebas ni scripts de demo),
ejecutando como usuario no-root `noti` y arrancando directamente con Uvicorn.

Alembic solo requiere `DATABASE_URL` para migrar; la API requiere `SECRET_KEY`
y `DATABASE_URL` apuntando a tu instancia de PostgreSQL (por ejemplo, AWS RDS).

Con esas variables en un archivo privado `.env.production` (o inyectadas por tu
gestor de secretos), construye la imagen, ejecuta las migraciones como proceso
previo de despliegue y arranca la API:

```sh
docker build -t noti-api .
docker run --rm --env-file .env.production noti-api python -m alembic upgrade head
docker run --rm --env-file .env.production -p 127.0.0.1:8000:8000 noti-api
```

Si inyectas las variables desde un gestor de secretos o desde el entorno del
host en lugar de un archivo, reemplaza `--env-file .env.production` por
`-e DATABASE_URL` (para migrar) y `-e DATABASE_URL -e SECRET_KEY` (para la API).

Ejecuta las migraciones una vez por despliegue antes de arrancar o actualizar
las réplicas de la API. Si la publicas, usa HTTPS y proporciona `SECRET_KEY` y
`DATABASE_URL` mediante el gestor de secretos de tu plataforma.

## Instalación y arranque local

Requiere Python 3.14 o superior, `uv` y una instancia de PostgreSQL (puedes usar
el servicio `db` de Docker Compose). Ejecuta todos los comandos desde la raíz del
proyecto.

1. Instala las dependencias, incluidas las herramientas de desarrollo:

   ```powershell
   uv sync --dev
   ```

2. Copia `.env.example` a `.env` en la raíz y define `SECRET_KEY`,
   `POSTGRES_PASSWORD` y `DATABASE_URL`:

   ```powershell
   Copy-Item .env.example .env
   uv run python -c "import secrets; print(secrets.token_hex(32))"
   ```

   Alembic requiere `DATABASE_URL` y la API requiere `SECRET_KEY` y
   `DATABASE_URL` (definidas en `.env` o en el entorno del proceso).
   No publiques `.env` ni respaldos de la base; están excluidos de Git.

3. Levanta solo PostgreSQL con Docker Compose (si no usas una instancia local):

   ```powershell
   docker compose up -d db
   ```

4. Crea o actualiza el esquema antes de iniciar la API:

   ```powershell
   uv run alembic upgrade head
   uv run alembic current
   ```

   En una base nueva, Alembic crea las tablas recorriendo todo el historial.
   En una base versionada, aplica únicamente las revisiones pendientes.
   El arranque de FastAPI ya no crea ni actualiza tablas automáticamente.

5. Inicia el servidor:

   ```powershell
   uv run fastapi dev src/noti_api/main.py
   ```

   Documentación interactiva: <http://127.0.0.1:8000/docs>.
   Los endpoints utilizan el prefijo `/v1`.

## Bases existentes e historial

Si la base contiene tablas pero no tiene historial Alembic, no ejecutes
`upgrade head` directamente: primero hay que verificar qué esquema tiene,
crear un respaldo y registrar exclusivamente la revisión que realmente cumple.
`stamp` registra una versión; no transforma el esquema ni rellena datos.
No utilices `stamp head` para omitir cambios pendientes.

El historial actual contiene:

- `3b3b76b69d3e`: esquema original.
- `671a3c92fa93`: claves Unicode, llenado de registros existentes y unicidad.
- `c48f62a0917d`: retirada de unicidad redundante en los valores originales.
- `5f2422d3d16e`: tabla `"user"` renombrada a `users`, constraints alineadas a la convención `_uniq`/`_pkey` y ampliación de columnas en `notification` y `notification_delivery`.

Antes de una migración sobre una base con datos, detén la API, crea un respaldo
con `pg_dump` (o snapshot de RDS) y comprueba la revisión sobre una copia.
Las migraciones con llenado de datos se ejecutan con conexión a la base;
no basta con generar SQL offline. No edites revisiones ya aplicadas.

Para cambios futuros, prepara y revisa una nueva revisión:

```powershell
uv run alembic revision --autogenerate -m "describe el cambio"
```

La generación automática es un borrador: no decide cómo transformar datos.
Revisa `upgrade` y `downgrade` antes de aplicarla.
Después de aplicar puedes comprobar la alineación con los modelos:

```powershell
uv run alembic check
```

## Pruebas

Atajos multiplataforma (Windows, macOS y Linux) con `poethepoet` — ejecuta
`uv run poe` para ver todas las tareas disponibles (`dev`, `test`, `test-unit`,
`lint`, `db-test-stop`):

```sh
uv run poe test-unit  # Solo unitarios (sin Docker ni base de datos)
uv run poe test       # Asegura db-test en RAM (127.0.0.1:5433) y corre toda la suite
uv run poe lint       # Verifica ruff check y ruff format
```

Si prefieres ejecutar los pasos manualmente (por ejemplo en CI o para filtrar tests):

```sh
docker compose --profile test up -d --wait db-test
uv sync --locked --dev
uv run --locked pytest -q
```

La suite cubre transacciones, autenticación, duplicados, permisos, política de
contraseñas, cliente HIBP y entregas. Los tests de integración usan una instancia
PostgreSQL dedicada (`TEST_DATABASE_URL`), aplican Alembic una sola vez por
sesión y limpian las tablas con `TRUNCATE` entre cada test. Cuando termines,
puedes detener el contenedor de pruebas con `uv run poe db-test-stop`.

Para verificar estilo, formato y activar los hooks locales antes de cada commit:

```sh
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pre-commit install
```

## Organización

```text
src/noti_api/
├── application/
│   ├── auth/           # Registro, login, sesión y política de contraseñas
│   ├── notifications/  # Casos de uso, contratos y DTOs
│   ├── users/          # Gestión de perfil y repositorios de usuario
│   ├── security/       # Contratos de hashing, tokens y verificación HIBP
│   └── unit_of_work.py
├── infrastructure/
│   ├── persistence/    # Modelos, repositorios, sesiones y transacciones
│   ├── security/       # Implementaciones con pwdlib y JWT
│   ├── clients/        # Clientes HTTP externos (HIBP k-anonymity)
│   └── channels/       # Proveedores simulados
├── presentation/
│   ├── routers/
│   ├── schemas/
│   └── dependencies/   # Autenticación HTTP y construcción de servicios
└── main.py
```

Aplicación no importa FastAPI, SQLAlchemy ni implementaciones de infraestructura.
Los servicios controlan las transacciones mediante Unit of Work; los repositorios
escriben con `flush`, y la unidad de trabajo confirma o revierte y cierra la sesión.

## Comportamiento relevante

- El registro aplica una política local de contraseñas (longitud 8–128, sin
  contraseñas comunes ni fragmentos de username/email) y consulta Have I Been
  Pwned vía k-anonymity (`Add-Padding: true`, fail-open ante indisponibilidad).
- Username y email se comparan mediante claves NFC + `casefold()`, con índices
  únicos en la base. Se conserva el username original; el registro normaliza
  el email a minúsculas como en el comportamiento original.
- El teléfono es único por su valor exacto; no se normalizan formatos telefónicos.
- Registro comprueba duplicados y traduce también los conflictos de unicidad
  conocidos de PostgreSQL (`SQLSTATE 23505`). Otros errores de integridad no se ocultan.
- Las cuentas inactivas no reciben tokens con credenciales correctas (`403`).
  Credenciales incorrectas producen `401`. Cada petición protegida vuelve a
  comprobar el estado, de modo que desactivar invalida el acceso con tokens previos.
- PATCH y DELETE de usuarios permiten operar únicamente sobre la cuenta propia.
  DELETE desactiva la cuenta; no elimina el registro. Los perfiles públicos por
  identificador siguen siendo consultables incluso si el usuario está inactivo.
- Las notificaciones se borran lógicamente mediante `deleted_at`.
- El rollback de PostgreSQL no puede deshacer un mensaje ya enviado.

No hay recuperación de contraseña ni reactivación de cuentas implementadas;
restablecer una contraseña no debería reactivar implícitamente una cuenta
desactivada.
