# CountryData

![CI](https://github.com/alvpencar22/CountryData/actions/workflows/ci.yml/badge.svg)

Pipeline ETL en Python para extraer datos de países, normalizarlos, almacenarlos en PostgreSQL y generar un reporte CSV reproducible.

## Descripción del pipeline

El script principal `run.py` ejecuta las siguientes etapas en orden:

1. **Extracción (`extract.py`)**: `fetch_data()` realiza una petición `GET` a `https://countries.dev/countries` y devuelve la lista de registros JSON.
2. **Transformación (`transform.py`)**:
   - `limpiar(df)`: normaliza `alpha2Code` a `country` (`strip + upper`), descarta códigos que no cumplan `^[A-Z]{2}$`, extrae `lat` y `lng` desde `latlng`, convierte `independent` a booleano válido o nulo, y conserva nulos sin inventar datos.
   - `deduplicar(df)`: elimina duplicados por `country` conservando la primera ocurrencia.
   - `enriquecer(df)`: asegura el orden exacto de columnas (`country`, `name`, `region`, `population`, `lat`, `lng`, `independent`) y sus tipos correspondientes.
3. **Carga (`load.py`)**: `cargar(df)` crea la tabla `paises` en PostgreSQL si no existe y ejecuta un `UPSERT` idempotente (`ON CONFLICT (country) DO UPDATE`) en una única transacción.
4. **Reporte (`report.py`)**: `generar()` consulta la tabla `paises` y genera el archivo CSV de reporte con métricas de resumen (`total_paises`, `indep_verdadero`, `poblacion_media`) y el `top_10` por población.

## Resultados

Tras ejecutar el pipeline se cargan 250 países en la base de datos (250 distintos, sin duplicados) y se genera el CSV en `output/reporte_paises.csv`. El resumen del CSV es: total_paises = 250, indep_verdadero = 202, poblacion_media = 31037752.44. El CSV también incluye el top 10 de países por población.

## Instalación

### Requisitos

- Python 3.13
- `pip`
- PostgreSQL 16 (o compatible)
- Docker y Docker Compose (opcional, para ejecución en contenedores)

### Dependencias

Instala las dependencias de ejecución del pipeline:

```bash
pip install -r requirements.txt
```

Para desarrollo local, tests y análisis con Ruff, instala las dependencias de desarrollo (incluye `-r requirements.txt`):

```bash
pip install -r requirements-dev.txt
```

## Variables de entorno

| Variable | Obligatoria | Valor por defecto | Descripción |
| --- | --- | --- | --- |
| `DATABASE_URL` | Sí | — | Cadena de conexión a PostgreSQL utilizada por `load.py` y `report.py` (por ejemplo, `postgresql://postgres:postgres@localhost:5432/datapulse`). |
| `REPORT_PATH` | No | `reporte_paises.csv` | Ruta donde `report.py` guarda el CSV generado. Si el directorio padre no existe, se crea automáticamente. |

## Ejecución local

1. Asegúrate de tener una instancia de PostgreSQL en marcha y accesible.
2. Configura `DATABASE_URL` (y opcionalmente `REPORT_PATH`):

```bash
# Linux / macOS
export DATABASE_URL="postgresql://postgres:postgres@localhost:5432/datapulse"
export REPORT_PATH="output/reporte_paises.csv"

# Windows PowerShell
$env:DATABASE_URL="postgresql://postgres:postgres@localhost:5432/datapulse"
$env:REPORT_PATH="output/reporte_paises.csv"
```

3. Ejecuta el pipeline completo:

```bash
python run.py
```

Al finalizar, el reporte CSV quedará en la ruta indicada por `REPORT_PATH` (o en `./reporte_paises.csv` si no se definió la variable).

## Bases de datos

El proyecto utiliza dos bases de datos PostgreSQL separadas para aislar los datos del pipeline de los tests destructivos:

- **`datapulse`**: base de datos principal utilizada por la ejecución normal del pipeline (`run.py` y el servicio `pipeline` en `docker-compose.yml`).
- **`datapulse_test`**: base de datos dedicada a los tests de integración (`tests/test_load_integration.py` y `tests/test_report_integration.py`), los cuales ejecutan `TRUNCATE TABLE paises`. Al levantar el contenedor `db` por primera vez, el script `db/init/01-create-datapulse_test.sql` crea automáticamente `datapulse_test`, y `assert_test_database()` (`tests/integration_utils.py`) verifica que los tests solo se ejecuten contra esta base de datos.

## Ejecución mediante Docker Compose

El archivo `docker-compose.yml` define dos servicios:

- **`db`** (`postgres:16-alpine`): base de datos PostgreSQL `datapulse` (y `datapulse_test` vía `db/init/01-create-datapulse_test.sql` montado en `/docker-entrypoint-initdb.d:ro`), con verificación de salud (`pg_isready`), volumen persistente `postgres_data` en `/var/lib/postgresql/data` y puerto publicado en `127.0.0.1:5432:5432`.
- **`pipeline`**: construye la imagen Python 3.13 desde `Dockerfile`, espera a que `db` esté saludable (`service_healthy`), configura `DATABASE_URL` apuntando a `datapulse` y `REPORT_PATH=/app/output/reporte_paises.csv`, y monta `./output:/app/output`.

Flujo habitual con Docker Compose:

```bash
# Arrancar PostgreSQL en segundo plano (o `docker compose up -d db` para iniciar solo la base de datos)
docker compose up -d

# Ejecutar el pipeline en un contenedor temporal que se elimina al finalizar
docker compose run --rm pipeline
```

Al finalizar, el reporte generado estará disponible en el host en `output/reporte_paises.csv`.

Si necesitas reconstruir la imagen y ejecutar ambos servicios en primer plano:

```bash
docker compose up --build
```

Para detener los contenedores conservando los datos de PostgreSQL:

```bash
docker compose down
```

> **Nota:** `docker compose down -v` elimina el volumen `postgres_data` junto con todos los datos almacenados en PostgreSQL. **No es un procedimiento habitual**; úsalo únicamente si deseas reiniciar por completo las bases de datos desde cero.

## Tests

Asegúrate de tener instaladas las dependencias de desarrollo (`pip install -r requirements-dev.txt`) y ejecuta:

```bash
python -m pytest
```

- Los tests unitarios se ejecutan sin conexión a Internet ni base de datos.
- Los tests de integración (`tests/test_load_integration.py` y `tests/test_report_integration.py`) utilizan la base de datos **`datapulse_test`** por defecto (`postgresql://postgres:postgres@localhost:5432/datapulse_test` cuando `DATABASE_URL` no está definida), y verifican mediante `assert_test_database()` que la conexión apunta exactamente a `datapulse_test` antes de truncar la tabla `paises`.
- Puedes ejecutarlos localmente levantando PostgreSQL con Docker Compose (`docker compose up -d db`), ya que `db/init/01-create-datapulse_test.sql` crea `datapulse_test` automáticamente.

## Ruff

La configuración de Ruff está definida en `pyproject.toml` (`line-length = 88`).

Comprobar reglas de lint:

```bash
ruff check .
```

Comprobar formato sin modificar archivos:

```bash
ruff format --check .
```

## Estructura de archivos

```text
CountryData/
├── .github/
│   └── workflows/
│       └── ci.yml           # Integración continua (Ruff y pytest con datapulse_test)
├── db/
│   └── init/
│       └── 01-create-datapulse_test.sql  # Crea la BD datapulse_test al inicializar Postgres
├── tests/                   # Tests unitarios e integración (integration_utils.py, test_*_integration.py)
├── .dockerignore            # Exclusiones del contexto de build de Docker
├── .gitignore               # Archivos y directorios ignorados por Git (incluye output/)
├── Dockerfile               # Imagen Python 3.13-slim para ejecutar el pipeline
├── NOTICE                   # Aviso de atribución de datos y estado de licencia
├── README.md                # Documentación del proyecto
├── docker-compose.yml       # Orquestación de PostgreSQL y el servicio pipeline
├── extract.py               # Extracción de datos desde countries.dev
├── load.py                  # Creación de tabla paises y carga UPSERT en PostgreSQL
├── pyproject.toml           # Configuración de pytest y Ruff
├── report.py                # Consulta a PostgreSQL y generación del reporte CSV
├── requirements-dev.txt     # Dependencias de desarrollo (incluye pytest y ruff)
├── requirements.txt         # Dependencias de ejecución con versiones fijadas
├── run.py                   # Punto de entrada del pipeline ETL completo
└── transform.py             # Limpieza, deduplicación y tipado de registros
```

## Origen de datos y atribución

Los datos de países se obtienen de [countries.dev](https://countries.dev/countries).

El sitio de origen (`https://countries.dev/countries`) no declara una licencia explícita para el conjunto de datos publicado, por lo que se requiere mantener la atribución adecuada a la fuente original al utilizar, redistribuir o referenciar los datos extraídos o los reportes derivados.

Consulta el archivo `NOTICE` para más detalles sobre la atribución de los datos y los derechos sobre el código de este repositorio.
