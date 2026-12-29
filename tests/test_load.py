from unittest.mock import MagicMock, patch

import pandas as pd
import psycopg2
import pytest

import load
from transform import COLUMNS


def _make_mock_conn() -> tuple[MagicMock, MagicMock]:
    """Crea una conexión simulada con context manager hooks."""
    conn = MagicMock()
    cur = MagicMock()

    conn.__enter__.return_value = conn

    def conn_exit(exc_type, exc_val, exc_tb) -> bool:
        if exc_type is None:
            conn.commit()
        else:
            conn.rollback()
        return False

    conn.__exit__.side_effect = conn_exit

    cur.__enter__.return_value = cur

    def cur_exit(exc_type, exc_val, exc_tb) -> bool:
        cur.close()
        return False

    cur.__exit__.side_effect = cur_exit
    conn.cursor.return_value = cur
    return conn, cur


@pytest.fixture
def sample_df() -> pd.DataFrame:
    """Crea un DataFrame de ejemplo con valores válidos, NaN y None."""
    return pd.DataFrame(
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
                "country": "XX",
                "name": float("nan"),
                "region": None,
                "population": float("nan"),
                "lat": float("nan"),
                "lng": None,
                "independent": None,
            },
        ],
        columns=COLUMNS,
    )


def test_cargar_creates_table_upserts_and_converts_nulls(
    monkeypatch: pytest.MonkeyPatch, sample_df: pd.DataFrame
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost:5432/db")
    conn, cur = _make_mock_conn()

    with patch("load.psycopg2.connect", return_value=conn) as mock_connect:
        count = load.cargar(sample_df)

    mock_connect.assert_called_once_with("postgresql://user:pass@localhost:5432/db")
    assert count == 2

    create_sql = cur.execute.call_args.args[0]
    assert "CREATE TABLE IF NOT EXISTS paises" in create_sql

    cur.executemany.assert_called_once()
    upsert_sql, rows = cur.executemany.call_args.args
    assert "ON CONFLICT (country) DO UPDATE" in upsert_sql

    assert rows[0] == ("AF", "Afganistán", "Asia", 40218234, 33.0, 65.0, True)
    assert rows[1] == ("XX", None, None, None, None, None, None)
    assert all(val is None for val in rows[1][1:])


def test_cargar_empty_dataframe_skips_executemany(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost:5432/db")
    conn, cur = _make_mock_conn()
    empty_df = pd.DataFrame(columns=COLUMNS)

    with patch("load.psycopg2.connect", return_value=conn):
        count = load.cargar(empty_df)

    assert count == 0
    cur.execute.assert_called_once()
    assert "CREATE TABLE IF NOT EXISTS paises" in cur.execute.call_args.args[0]
    cur.executemany.assert_not_called()
    conn.commit.assert_called_once()
    cur.close.assert_called_once()
    conn.close.assert_called_once()


def test_cargar_commits_and_closes_cursor_and_connection(
    monkeypatch: pytest.MonkeyPatch, sample_df: pd.DataFrame
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost:5432/db")
    conn, cur = _make_mock_conn()

    with patch("load.psycopg2.connect", return_value=conn):
        load.cargar(sample_df)

    conn.__enter__.assert_called_once()
    conn.__exit__.assert_called_once_with(None, None, None)
    cur.__enter__.assert_called_once()
    cur.__exit__.assert_called_once_with(None, None, None)
    conn.commit.assert_called_once()
    conn.rollback.assert_not_called()
    cur.close.assert_called_once()
    conn.close.assert_called_once()


def test_cargar_rolls_back_and_closes_on_execute_error(
    monkeypatch: pytest.MonkeyPatch, sample_df: pd.DataFrame
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost:5432/db")
    conn, cur = _make_mock_conn()
    cur.execute.side_effect = RuntimeError("DDL failed")

    with (
        patch("load.psycopg2.connect", return_value=conn),
        pytest.raises(RuntimeError, match="DDL failed"),
    ):
        load.cargar(sample_df)

    conn.commit.assert_not_called()
    conn.rollback.assert_called_once()
    cur.close.assert_called_once()
    conn.close.assert_called_once()


def test_cargar_propagates_connection_error(
    monkeypatch: pytest.MonkeyPatch, sample_df: pd.DataFrame
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost:5432/db")

    with (
        patch(
            "load.psycopg2.connect",
            side_effect=psycopg2.OperationalError("connection refused"),
        ),
        pytest.raises(psycopg2.OperationalError, match="connection refused"),
    ):
        load.cargar(sample_df)
