import csv
import os
from pathlib import Path
from typing import Any

import psycopg2

CSV_HEADER = [
    "tipo_registro",
    "metrica",
    "valor",
    "country",
    "name",
    "region",
    "population",
    "lat",
    "lng",
    "independent",
]

QUERY_SQL = (
    "SELECT country, name, region, population, lat, lng, independent FROM paises"
)
OUTPUT_FILENAME = "reporte_paises.csv"


def _csv_value(value: Any) -> Any:
    """Devuelve cadena vacía si el valor es None."""
    return "" if value is None else value


def generar() -> str:
    """Lee paises de PostgreSQL y escribe el CSV."""
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise ValueError("DATABASE_URL environment variable is not set")

    conn = psycopg2.connect(database_url)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(QUERY_SQL)
            rows = cur.fetchall()
    finally:
        conn.close()

    total_paises = len(rows)
    indep_verdadero = sum(1 for row in rows if row[6] is True)
    populations = [row[3] for row in rows if row[3] is not None]
    poblacion_media: float | str = (
        round(sum(populations) / len(populations), 2) if populations else ""
    )

    top_10_rows = sorted(
        (row for row in rows if row[3] is not None),
        key=lambda row: (-row[3], row[0] or ""),
    )[:10]

    output_path = Path(os.environ.get("REPORT_PATH", OUTPUT_FILENAME))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(CSV_HEADER)

        resumen_metrics = [
            ("total_paises", total_paises),
            ("indep_verdadero", indep_verdadero),
            ("poblacion_media", poblacion_media),
        ]
        for metrica, valor in resumen_metrics:
            writer.writerow(["resumen", metrica, valor, "", "", "", "", "", "", ""])

        for row in top_10_rows:
            country, name, region, population, lat, lng, independent = row
            writer.writerow(
                [
                    "top_10",
                    "top_10",
                    population,
                    _csv_value(country),
                    _csv_value(name),
                    _csv_value(region),
                    _csv_value(population),
                    _csv_value(lat),
                    _csv_value(lng),
                    _csv_value(independent),
                ]
            )

    return str(output_path)
