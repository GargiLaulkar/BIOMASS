"""
Rainfall values are district normals (climatology), not forecasts.

Loads IMD district rainfall normals into the WeatherData table and derives
the same seasonal/state temperature approximation used by feature engineering.
"""

import logging
import os
import sys
from datetime import date
from typing import Optional

import pandas as pd

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from database.models import WeatherData
from ml.data_ingestion.load_weather import load_weather_data
from ml.preprocessing.clean import clean_weather_data, DISTRICT_NAME_RECONCILIATION
from ml.preprocessing.feature_engineering import (
    CLIMATIC_SEASONAL_TEMPERATURES,
    STATE_THERMAL_OFFSETS,
)
from ml.preprocessing.validate import load_reference_geography

logger = logging.getLogger(__name__)

SEASONS = ("Kharif", "Rabi", "Summer", "Whole Year", "Default")


def normalize_state(value) -> str:
    return str(value).strip().upper()


def normalize_district(value) -> str:
    district = str(value).strip().upper()
    return DISTRICT_NAME_RECONCILIATION.get(district, district)


def load_weather_db(session, file_path: Optional[str] = None, commit: bool = True) -> dict:
    """Upsert IMD district normals into WeatherData using an injectable session."""
    raw = load_weather_data(file_path=file_path)
    weather = clean_weather_data(raw)
    reference = load_reference_geography()

    loaded = 0
    skipped = 0
    skipped_reasons = {}

    for _, row in weather.iterrows():
        state = normalize_state(row["STATE_UT_NAME"])
        district = normalize_district(row["DISTRICT"])

        valid_districts = reference.get(state, [])
        if state in reference and district not in valid_districts:
            skipped += 1
            skipped_reasons["unmatched_district"] = skipped_reasons.get("unmatched_district", 0) + 1
            continue

        rainfall_by_season = {
            "Kharif": float(row.get("Jun-Sep", 0.0)),
            "Rabi": float(row.get("Oct-Dec", 0.0)) + float(row.get("Jan-Feb", 0.0)),
            "Summer": float(row.get("Mar-May", 0.0)),
            "Whole Year": float(row.get("ANNUAL", 0.0)),
            "Default": float(row.get("ANNUAL", 0.0)),
        }

        for season in SEASONS:
            base_temp = CLIMATIC_SEASONAL_TEMPERATURES.get(
                season if season != "Default" else "Whole Year",
                27.0,
            )
            temperature = round(base_temp + STATE_THERMAL_OFFSETS.get(state, 0.0), 1)
            rainfall = round(rainfall_by_season[season], 1)

            existing = session.query(WeatherData).filter(
                WeatherData.state == state,
                WeatherData.district == district,
                WeatherData.season == season,
            ).first()

            if existing:
                existing.location = district
                existing.date = date.today()
                existing.rainfall = rainfall
                existing.temperature = temperature
                existing.humidity = 0.0
                existing.rainfall_mm = rainfall
                existing.temperature_c = temperature
                existing.source = "imd_district_normal"
            else:
                session.add(WeatherData(
                    location=district,
                    date=date.today(),
                    rainfall=rainfall,
                    temperature=temperature,
                    humidity=0.0,
                    state=state,
                    district=district,
                    season=season,
                    rainfall_mm=rainfall,
                    temperature_c=temperature,
                    source="imd_district_normal",
                ))
            loaded += 1

    if commit:
        session.commit()
    else:
        session.flush()

    result = {
        "loaded": loaded,
        "skipped": skipped,
        "skipped_reasons": skipped_reasons,
    }
    logger.info(
        "WeatherData load complete: loaded=%s skipped=%s reasons=%s",
        loaded,
        skipped,
        skipped_reasons,
    )
    return result


# Backward-friendly alias
load_weather_to_db = load_weather_db


def main() -> None:
    from database.db import SessionLocal, engine
    from database.models import Base

    Base.metadata.create_all(bind=engine)

    session = SessionLocal()
    try:
        result = load_weather_db(session, commit=True)
        print(
            "WeatherData loaded: "
            f"{result['loaded']} rows; skipped={result['skipped']} "
            f"reasons={result['skipped_reasons']}"
        )
    finally:
        session.close()


if __name__ == "__main__":
    main()
