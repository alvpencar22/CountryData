import re
from typing import Any

import numpy as np
import pandas as pd

COLUMNS = ["country", "name", "region", "population", "lat", "lng", "independent"]
_ALPHA2_RE = re.compile(r"^[A-Z]{2}$")


def _is_null(value: Any) -> bool:
    """Comprueba si un valor es nulo o falta."""
    if value is None:
        return True
    if isinstance(value, (list, tuple, dict, set, np.ndarray)):
        return False
    return bool(pd.isna(value))


def _normalize_alpha2(value: Any) -> str | None:
    """Normaliza el código de país a mayúsculas, o None si es inválido."""
    if not isinstance(value, str):
        return None
    normalized = value.strip().upper()
    if _ALPHA2_RE.fullmatch(normalized):
        return normalized
    return None


def _is_number(value: Any) -> bool:
    """Comprueba si un valor es numérico y no nulo ni booleano."""
    if isinstance(value, (bool, np.bool_)):
        return False
    if not isinstance(value, (int, float, np.number)):
        return False
    return not bool(pd.isna(value))


def _extract_lat_lng(value: Any) -> tuple[float | None, float | None]:
    """Extrae (lat, lng) de una lista de 2 números, o (None, None)."""
    if isinstance(value, (list, tuple)) and len(value) == 2:
        lat, lng = value[0], value[1]
        if _is_number(lat) and _is_number(lng):
            return float(lat), float(lng)
    return None, None


def _clean_optional_str(value: Any) -> str | None:
    """Mantiene los valores nulos o los convierte a texto."""
    if _is_null(value):
        return None
    return value if isinstance(value, str) else str(value)


def _clean_optional_number(value: Any) -> int | float | None:
    """Mantiene los nulos, rechaza booleanos y conserva los números válidos."""
    if _is_null(value) or isinstance(value, (bool, np.bool_)):
        return None
    if isinstance(value, (int, float, np.number)):
        return int(value) if isinstance(value, (int, np.integer)) else float(value)
    try:
        numeric = pd.to_numeric(value)
    except (TypeError, ValueError):
        return None
    if _is_null(numeric):
        return None
    return int(numeric) if isinstance(numeric, (int, np.integer)) else float(numeric)


def _clean_optional_bool(value: Any) -> bool | None:
    """Convierte booleanos a bool de Python; el resto a None."""
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    return None


def limpiar(df: pd.DataFrame) -> pd.DataFrame:
    """Limpia y normaliza los registros crudos al esquema canónico."""
    if df.empty or "alpha2Code" not in df.columns:
        return pd.DataFrame(columns=COLUMNS)

    records: list[dict[str, Any]] = []
    for row in df.to_dict(orient="records"):
        country = _normalize_alpha2(row.get("alpha2Code"))
        if country is None:
            continue

        lat, lng = _extract_lat_lng(row.get("latlng"))
        records.append(
            {
                "country": country,
                "name": _clean_optional_str(row.get("name")),
                "region": _clean_optional_str(row.get("region")),
                "population": _clean_optional_number(row.get("population")),
                "lat": lat,
                "lng": lng,
                "independent": _clean_optional_bool(row.get("independent")),
            }
        )

    if not records:
        return pd.DataFrame(columns=COLUMNS)
    return pd.DataFrame(records, columns=COLUMNS)


def deduplicar(df: pd.DataFrame) -> pd.DataFrame:
    """Elimina duplicados, conservando la primera."""
    return df.drop_duplicates(subset="country", keep="first").reset_index(drop=True)


def enriquecer(df: pd.DataFrame) -> pd.DataFrame:
    """Fija el orden de columnas y los tipos sin cambiar los valores."""
    result = df[COLUMNS].copy()
    result["country"] = result["country"].astype("string")
    result["name"] = result["name"].astype("string")
    result["region"] = result["region"].astype("string")

    population = pd.to_numeric(result["population"], errors="coerce")
    if not pd.api.types.is_numeric_dtype(population):
        population = population.astype("float64")
    result["population"] = population

    result["lat"] = pd.to_numeric(result["lat"], errors="coerce").astype("float64")
    result["lng"] = pd.to_numeric(result["lng"], errors="coerce").astype("float64")
    result["independent"] = result["independent"].astype("boolean")
    return result
