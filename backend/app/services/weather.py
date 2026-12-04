import json
import logging
import math
from typing import Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

logger = logging.getLogger(__name__)

OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
WEATHER_TIMEOUT_SECONDS = 4


def get_live_weather(latitude: object, longitude: object) -> Optional[dict]:
    """Return current Open-Meteo weather for valid farm coordinates, or None on failure.

    The caller owns fallback selection so an unavailable provider never blocks a
    biomass prediction and can never be represented as live data.
    """
    try:
        lat = float(latitude)
        lon = float(longitude)
    except (TypeError, ValueError):
        logger.info("Live weather skipped because farm coordinates are missing or invalid")
        return None

    if not (math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
        logger.info("Live weather skipped because farm coordinates are outside valid ranges")
        return None

    query = urlencode({
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,precipitation",
        "temperature_unit": "celsius",
        "precipitation_unit": "mm",
        "timezone": "auto",
    })
    try:
        with urlopen(
            f"{OPEN_METEO_FORECAST_URL}?{query}", timeout=WEATHER_TIMEOUT_SECONDS
        ) as response:
            payload = json.loads(response.read().decode("utf-8"))
        current = payload.get("current") if isinstance(payload, dict) else None
        temperature = current.get("temperature_2m") if isinstance(current, dict) else None
        rainfall = current.get("precipitation") if isinstance(current, dict) else None
        temperature = float(temperature)
        rainfall = float(rainfall)
        if not (math.isfinite(temperature) and math.isfinite(rainfall)):
            raise ValueError("Open-Meteo returned non-finite weather values")
    except (HTTPError, URLError, OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        logger.info("Live weather unavailable for coordinates %.4f, %.4f: %s", lat, lon, exc)
        return None

    return {
        "temperature_c": temperature,
        "rainfall_mm": rainfall,
        "source": "live_weather",
        "note": "Live Open-Meteo current conditions for this farm's coordinates; precipitation is the current reported amount, not a historical average.",
    }
