import csv
import os
from pathlib import Path

import pytest

from tests.integration_utils import assert_test_database


def test_generar_integration_from_postgres(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Comprueba que generar consulta PostgreSQL y escribe el CSV esperado."""
    database_url = os.environ.get(
        "DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/datapulse_test"
    )
    os.environ.setdefault("DATABASE_URL", database_url)

    import pandas as pd
    import psycopg2

    import load
    import report

    conn = psycopg2.connect(database_url)
    assert_test_database(conn)
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT to_regclass('public.paises')")
            if cur.fetchone()[0] is not None:
                cur.execute("TRUNCATE TABLE paises")
    finally:
        conn.close()

    df = pd.DataFrame(
        [
            {
                "country": "AF",
                "name": "Afganistán",
                "region": "Asia",
                "population": 40218234,
                "lat": 33.0,
                "lng": 65.0,
                "independent": True,
            },
            {
                "country": "ES",
                "name": "España",
                "region": "Europe",
                "population": 47351567,
                "lat": 40.0,
                "lng": -4.0,
                "independent": False,
            },
        ]
    )

    out_file = tmp_path / "reporte_paises.csv"
    monkeypatch.setattr(report, "OUTPUT_FILENAME", str(out_file))

    try:
        load.cargar(df)
        result_path = report.generar()

        assert result_path == str(out_file)
        assert out_file.exists()

        with out_file.open(encoding="utf-8", newline="") as file:
            csv_rows = list(csv.reader(file))

        assert csv_rows[0] == [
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
        assert csv_rows[1:4] == [
            ["resumen", "total_paises", "2", "", "", "", "", "", "", ""],
            ["resumen", "indep_verdadero", "1", "", "", "", "", "", "", ""],
            ["resumen", "poblacion_media", "43784900.5", "", "", "", "", "", "", ""],
        ]

        top_10_rows = csv_rows[4:]
        assert 1 <= len(top_10_rows) <= 10
        assert top_10_rows == [
            [
                "top_10",
                "top_10",
                "47351567",
                "ES",
                "España",
                "Europe",
                "47351567",
                "40.0",
                "-4.0",
                "False",
            ],
            [
                "top_10",
                "top_10",
                "40218234",
                "AF",
                "Afganistán",
                "Asia",
                "40218234",
                "33.0",
                "65.0",
                "True",
            ],
        ]
    finally:
        cleanup_conn = psycopg2.connect(database_url)
        assert_test_database(cleanup_conn)
        try:
            with cleanup_conn, cleanup_conn.cursor() as cur:
                cur.execute("SELECT to_regclass('public.paises')")
                if cur.fetchone()[0] is not None:
                    cur.execute("TRUNCATE TABLE paises")
        finally:
            cleanup_conn.close()
