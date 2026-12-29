import json
from pathlib import Path

import pandas as pd
import pytest

from transform import deduplicar, enriquecer, limpiar

EXPECTED_COLUMNS = [
    "country",
    "name",
    "region",
    "population",
    "lat",
    "lng",
    "independent",
]
FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "sample.json"


@pytest.fixture
def raw_df() -> pd.DataFrame:
    """Carga el fixture de ejemplo en un DataFrame."""
    with FIXTURE_PATH.open(encoding="utf-8") as file:
        records = json.load(file)
    return pd.DataFrame(records)


def test_limpiar_filters_invalid_and_extracts_fields(raw_df: pd.DataFrame) -> None:
    cleaned = limpiar(raw_df)

    assert list(cleaned.columns) == EXPECTED_COLUMNS
    assert len(cleaned) == 2
    assert list(cleaned["country"]) == ["AF", "AF"]
    assert list(cleaned["name"]) == ["Afganistán", "Afganistán (dup)"]
    assert cleaned["lat"].iloc[0] == 33
    assert cleaned["lng"].iloc[0] == 65
    assert bool(cleaned["independent"].iloc[0]) is True


def test_limpiar_normalizes_alpha2_and_handles_nulls() -> None:
    df = pd.DataFrame(
        [
            {
                "name": None,
                "alpha2Code": " es ",
                "region": None,
                "population": None,
                "latlng": [40],
                "independent": "true",
            },
            {
                "name": "Bad",
                "alpha2Code": "1A",
                "region": "Europe",
                "population": 100,
                "latlng": [10, 20],
                "independent": False,
            },
        ]
    )

    cleaned = limpiar(df)

    assert len(cleaned) == 1
    assert cleaned["country"].iloc[0] == "ES"
    assert pd.isna(cleaned["name"].iloc[0])
    assert pd.isna(cleaned["region"].iloc[0])
    assert pd.isna(cleaned["population"].iloc[0])
    assert pd.isna(cleaned["lat"].iloc[0])
    assert pd.isna(cleaned["lng"].iloc[0])
    assert pd.isna(cleaned["independent"].iloc[0])


def test_deduplicar_keeps_first_occurrence(raw_df: pd.DataFrame) -> None:
    cleaned = limpiar(raw_df)
    deduped = deduplicar(cleaned)

    assert len(deduped) == 1
    assert deduped["country"].iloc[0] == "AF"
    assert deduped["name"].iloc[0] == "Afganistán"


def test_enriquecer_preserves_columns_order_and_dtypes(raw_df: pd.DataFrame) -> None:
    cleaned = limpiar(raw_df)
    deduped = deduplicar(cleaned)
    enriched = enriquecer(deduped)

    assert list(enriched.columns) == EXPECTED_COLUMNS
    assert pd.api.types.is_string_dtype(enriched["country"])
    assert pd.api.types.is_string_dtype(enriched["name"])
    assert pd.api.types.is_string_dtype(enriched["region"])
    assert pd.api.types.is_numeric_dtype(enriched["population"])
    assert pd.api.types.is_numeric_dtype(enriched["lat"])
    assert pd.api.types.is_numeric_dtype(enriched["lng"])
    assert pd.api.types.is_bool_dtype(enriched["independent"])

    assert enriched["country"].iloc[0] == "AF"
    assert enriched["name"].iloc[0] == "Afganistán"
    assert enriched["region"].iloc[0] == "Asia"
    assert enriched["population"].iloc[0] == 40218234
    assert enriched["lat"].iloc[0] == 33.0
    assert enriched["lng"].iloc[0] == 65.0
    assert bool(enriched["independent"].iloc[0]) is True
