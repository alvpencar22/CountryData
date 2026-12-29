import pandas as pd

from extract import fetch_data
from load import cargar
from report import generar
from transform import deduplicar, enriquecer, limpiar


def main() -> None:
    """Run the full CountryData ETL and reporting pipeline."""
    raw_records = fetch_data()
    raw_df = pd.DataFrame(raw_records)

    cleaned_df = limpiar(raw_df)
    deduped_df = deduplicar(cleaned_df)
    enriched_df = enriquecer(deduped_df)

    loaded_count = cargar(enriched_df)
    report_path = generar()

    print(
        f"Pipeline completado: {loaded_count} países cargados. "
        f"Reporte generado en {report_path}."
    )


if __name__ == "__main__":
    main()
