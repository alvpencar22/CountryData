import os

from tests.integration_utils import assert_test_database


def test_cargar_integration_idempotent_upsert() -> None:
    """Comprueba que cargar crea paises y es idempotente."""
    database_url = os.environ.get(
        "DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/datapulse_test"
    )
    os.environ.setdefault("DATABASE_URL", database_url)

    import pandas as pd
    import psycopg2

    import load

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
            }
        ]
    )

    setup_conn = psycopg2.connect(database_url)
    assert_test_database(setup_conn)
    try:
        with setup_conn, setup_conn.cursor() as cur:
            cur.execute("SELECT to_regclass('public.paises')")
            row = cur.fetchone()
            if row is not None and row[0] is not None:
                cur.execute("TRUNCATE TABLE paises")
    finally:
        setup_conn.close()

    load.cargar(df)

    conn = psycopg2.connect(database_url)
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT to_regclass('public.paises')")
            assert cur.fetchone()[0] == "paises"
            cur.execute("SELECT COUNT(*) FROM paises")
            assert cur.fetchone()[0] == 1

        load.cargar(df)

        with conn, conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM paises")
            assert cur.fetchone()[0] == 1
    finally:
        conn.close()
