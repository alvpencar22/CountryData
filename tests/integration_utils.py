from typing import Any


def assert_test_database(conn: Any) -> None:
    """Comprueba que la conexión apunta a 'datapulse_test'."""
    with conn.cursor() as cur:
        cur.execute("SELECT current_database()")
        row = cur.fetchone()
    db_name = row[0] if row else None
    if db_name != "datapulse_test":
        msg = (
            "Destructive integration test must target 'datapulse_test'; "
            f"got '{db_name}'"
        )
        raise RuntimeError(msg)
