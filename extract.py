from typing import Any

import requests

COUNTRIES_URL = "https://countries.dev/countries"
REQUEST_TIMEOUT = 30


def fetch_data() -> list[dict[str, Any]]:
    """Obtiene los datos de países desde la API."""
    response = requests.get(COUNTRIES_URL, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, list):
        raise TypeError("Expected a JSON list from countries.dev API")
    return data
