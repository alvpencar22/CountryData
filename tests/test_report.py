import csv
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

import report

EXPECTED_HEADER = [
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


def _make_mock_conn(rows: list[tuple]) -> tuple[MagicMock, MagicMock]:
    """Crea una conexión simulada con las filas dadas."""
    conn = MagicMock()
    cur = MagicMock()
    cur.__enter__.return_value = cur

    def cur_exit(exc_type, exc_val, exc_tb) -> bool:
        cur.close()
        return False

    cur.__exit__.side_effect = cur_exit
    cur.fetchall.return_value = rows
    conn.cursor.return_value = cur
    return conn, cur


def test_generar_writes_header_summary_and_top_10(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    out_file = tmp_path / "reporte_paises.csv"
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost:5432/db")
    monkeypatch.setattr(report, "OUTPUT_FILENAME", str(out_file))

    db_rows = [
        ("US", "United States", "Americas", 331002651, 38.0, -97.0, True),
        ("BR", "Brazil", "Americas", 212559417, -10.0, -55.0, True),
        ("JP", "Japan", "Asia", 125836021, 36.0, 138.0, True),
        ("DE", "Germany", "Europe", 83240525, 51.0, 9.0, True),
        ("FR", "France", "Europe", 67391582, 46.0, 2.0, True),
        ("ES", "Spain", "Europe", 47351567, 40.0, -4.0, True),
        ("CL", "Chile", "Americas", 19116201, -30.0, -71.0, False),
        ("BE", "Belgium", "Europe", 11555997, 50.83, 4.0, True),
        ("BB", "Tie B", "Test", 1000, None, None, False),
        ("AA", "Tie A", "Test", 1000, 1.0, 2.0, True),
        ("ZZ", "Small", "Test", 501, 0.0, 0.0, None),
        ("NN", "No Pop", "Test", None, None, None, None),
    ]
    conn, cur = _make_mock_conn(db_rows)

    with patch("report.psycopg2.connect", return_value=conn) as mock_connect:
        result_path = report.generar()

    mock_connect.assert_called_once_with("postgresql://user:pass@localhost:5432/db")
    assert result_path == str(out_file)
    assert out_file.exists()

    executed_sql = cur.execute.call_args.args[0]
    assert "SELECT" in executed_sql.upper()
    assert "FROM PAISES" in executed_sql.upper()
    cur.close.assert_called_once()
    conn.close.assert_called_once()

    with out_file.open(encoding="utf-8", newline="") as file:
        csv_rows = list(csv.reader(file))

    assert csv_rows[0] == EXPECTED_HEADER
    assert len(csv_rows) == 1 + 3 + 10

    resumen_rows = csv_rows[1:4]
    assert resumen_rows == [
        ["resumen", "total_paises", "12", "", "", "", "", "", "", ""],
        ["resumen", "indep_verdadero", "8", "", "", "", "", "", "", ""],
        ["resumen", "poblacion_media", "81641496.55", "", "", "", "", "", "", ""],
    ]

    top_10_rows = csv_rows[4:]
    assert all(row[0] == "top_10" and row[1] == "top_10" for row in top_10_rows)
    assert [row[3] for row in top_10_rows] == [
        "US",
        "BR",
        "JP",
        "DE",
        "FR",
        "ES",
        "CL",
        "BE",
        "AA",
        "BB",
    ]
    assert top_10_rows[0] == [
        "top_10",
        "top_10",
        "331002651",
        "US",
        "United States",
        "Americas",
        "331002651",
        "38.0",
        "-97.0",
        "True",
    ]
    assert top_10_rows[9] == [
        "top_10",
        "top_10",
        "1000",
        "BB",
        "Tie B",
        "Test",
        "1000",
        "",
        "",
        "False",
    ]


def test_generar_excludes_null_population_and_non_true_independent(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    out_file = tmp_path / "reporte_paises.csv"
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost:5432/db")
    monkeypatch.setattr(report, "OUTPUT_FILENAME", str(out_file))

    db_rows = [
        ("XX", "Null Pop 1", "Test", None, None, None, None),
        ("YY", "Null Pop 2", "Test", None, 10.0, 20.0, False),
    ]
    conn, _ = _make_mock_conn(db_rows)

    with patch("report.psycopg2.connect", return_value=conn):
        report.generar()

    with out_file.open(encoding="utf-8", newline="") as file:
        csv_rows = list(csv.reader(file))

    assert csv_rows == [
        EXPECTED_HEADER,
        ["resumen", "total_paises", "2", "", "", "", "", "", "", ""],
        ["resumen", "indep_verdadero", "0", "", "", "", "", "", "", ""],
        ["resumen", "poblacion_media", "", "", "", "", "", "", "", ""],
    ]


def test_generar_empty_table(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    out_file = tmp_path / "reporte_paises.csv"
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost:5432/db")
    monkeypatch.setattr(report, "OUTPUT_FILENAME", str(out_file))

    conn, _ = _make_mock_conn([])

    with patch("report.psycopg2.connect", return_value=conn):
        result_path = report.generar()

    assert result_path == str(out_file)
    with out_file.open(encoding="utf-8", newline="") as file:
        csv_rows = list(csv.reader(file))

    assert csv_rows == [
        EXPECTED_HEADER,
        ["resumen", "total_paises", "0", "", "", "", "", "", "", ""],
        ["resumen", "indep_verdadero", "0", "", "", "", "", "", "", ""],
        ["resumen", "poblacion_media", "", "", "", "", "", "", "", ""],
    ]


def test_generar_missing_database_url_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(ValueError, match="DATABASE_URL"):
        report.generar()
