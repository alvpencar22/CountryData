import os
from typing import Any

import pandas as pd
import psycopg2

COLUMNS = ["country", "name", "region", "population", "lat", "lng", "independent"]

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS paises (
    country CHAR(2) PRIMARY KEY,
    name TEXT,
    region TEXT,
    population BIGINT,
    lat DOUBLE PRECISION,
    lng DOUBLE PRECISION,
    independent BOOLEAN
)
"""

UPSERT_SQL = """
INSERT INTO paises (country, name, region, population, lat, lng, independent)
VALUES (%s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (country) DO UPDATE SET
    name = EXCLUDED.name,
    region = EXCLUDED.region,
    population = EXCLUDED.population,
    lat = EXCLUDED.lat,
    lng = EXCLUDED.lng,
    independent = EXCLUDED.independent
"""


def _to_native_row(row: tuple[Any, ...]) -> tuple[Any, ...]:
    """Convierte valores nulos o extraños a Python nativo o None."""
    country, name, region, population, lat, lng, independent = row
    return (
        None if pd.isna(country) else str(country),
        None if pd.isna(name) else str(name),
        None if pd.isna(region) else str(region),
        None if pd.isna(population) else int(population),
        None if pd.isna(lat) else float(lat),
        None if pd.isna(lng) else float(lng),
        None if pd.isna(independent) else bool(independent),
    )


def cargar(df: pd.DataFrame) -> int:
    """Crea la tabla paises y guarda todos los datos de una vez."""
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise ValueError("DATABASE_URL environment variable is not set")

    rows = [
        _to_native_row(row) for row in df[COLUMNS].itertuples(index=False, name=None)
    ]

    conn = psycopg2.connect(database_url)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(CREATE_TABLE_SQL)
            if rows:
                cur.executemany(UPSERT_SQL, rows)
    finally:
        conn.close()

    return len(rows)
