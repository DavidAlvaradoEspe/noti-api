# Noti API

API de notificaciones con FastAPI, SQLAlchemy asíncrono y SQLite.
Los proveedores de email, SMS y push son simulados.

## Instalación y arranque local

Requiere Python 3.14 o superior y `uv`. Ejecuta todos los comandos desde
la raíz del proyecto: la ruta `./noti.db` depende del directorio actual.

1. Instala las dependencias, incluidas las herramientas de desarrollo:

   ```powershell
   uv sync --dev
   ```

2. Crea un archivo `.env` en la raíz con tu configuración local:

   ```dotenv
   SECRET_KEY=reemplaza-este-texto-por-una-clave-aleatoria
   ALGORITHM=HS256
   ACCESS_TOKEN_EXPIRE_MINUTES=30
   DATABASE_URL=sqlite+aiosqlite:///./noti.db
   ```

   La API y Alembic requieren `SECRET_KEY` y `DATABASE_URL`. Puedes definirlas
   en `.env` o en el entorno del proceso.

   Puedes generar una clave con este comando; guarda su resultado en `.env`:

   ```powershell
   uv run python -c "import secrets; print(secrets.token_hex(32))"
   ```

   No publiques `.env`, la base ni sus respaldos; están excluidos de Git.

3. Crea o actualiza el esquema antes de iniciar la API:

   ```powershell
   uv run alembic upgrade head
   uv run alembic current
   ```

   En una base nueva, Alembic crea las tablas recorriendo todo el historial.
   En una base versionada, aplica únicamente las revisiones pendientes.
   El arranque de FastAPI ya no crea ni actualiza tablas automáticamente.

4. Inicia el servidor:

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

Antes de una migración sobre una base con datos, detén la API, crea un respaldo
con la operación de backup de SQLite y comprueba la revisión sobre una copia.
Las migraciones con llenado de datos se ejecutan con conexión a la base;
no basta con generar SQL offline. No edites revisiones ya aplicadas.

Para cambios futuros, prepara y revisa una nueva revisión:

```powershell
uv run alembic revision --autogenerate -m "describe el cambio"
```

La generación automática es un borrador: no decide cómo transformar datos.
Revisa `upgrade` y `downgrade`, especialmente operaciones batch de SQLite.
Después de aplicar puedes comprobar la alineación con los modelos:

```powershell
uv run alembic check
```

## Organización

```text
src/noti_api/
├── application/
│   ├── notifications/  # Casos de uso, contratos y DTOs
│   ├── users/
│   ├── security/       # Contratos de hashing y tokens
│   └── unit_of_work.py
├── infrastructure/
│   ├── persistence/    # Modelos, repositorios, sesiones y transacciones
│   ├── security/       # Implementaciones con pwdlib y JWT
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

- Username y email se comparan mediante claves NFC + `casefold()`, con índices
  únicos en la base. Se conserva el username original; el registro normaliza
  el email a minúsculas como en el comportamiento original.
- El teléfono es único por su valor exacto; no se normalizan formatos telefónicos.
- Registro comprueba duplicados y traduce también los conflictos de unicidad
  conocidos de SQLite. Otros errores de integridad no se ocultan.
- Las cuentas inactivas no reciben tokens con credenciales correctas (`403`).
  Credenciales incorrectas producen `401`. Cada petición protegida vuelve a
  comprobar el estado, de modo que desactivar invalida el acceso con tokens previos.
- PATCH y DELETE de usuarios permiten operar únicamente sobre la cuenta propia.
  DELETE desactiva la cuenta; no elimina el registro. Los perfiles públicos por
  identificador siguen siendo consultables incluso si el usuario está inactivo.
- Las notificaciones se borran lógicamente mediante `deleted_at`.
- El rollback de SQLite no puede deshacer un mensaje ya enviado.

Las pruebas permanentes quedan pendientes. No hay recuperación de contraseña
ni reactivación de cuentas implementadas; restablecer una contraseña no debería
reactivar implícitamente una cuenta desactivada.
