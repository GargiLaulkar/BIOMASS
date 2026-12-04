import json
import logging
from datetime import date, timedelta
from sqlalchemy.orm import Session

from database.models import Farm, Crop, FarmCrop, WeatherData, YieldPrediction, BiomassPrediction
from ml.inference import predict_yield, get_model_metadata, get_yield_uncertainty
from ml.preprocessing.clean import DISTRICT_NAME_RECONCILIATION
from backend.app.services.weather import get_live_weather

logger = logging.getLogger(__name__)

DEFAULT_TEMPERATURE_C = 25.0
DEFAULT_RAINFALL_MM = 500.0


def _normalize_weather_key(value: str) -> str:
    normalized = str(value).strip().upper() if value else ""
    return DISTRICT_NAME_RECONCILIATION.get(normalized, normalized)

def calculate_biomass_prediction(farm_id: int, crop_id: int, cultivated_area: float, harvest_date: date, db: Session) -> dict:
    # 1. Fetch farm details
    farm = db.query(Farm).filter(Farm.id == farm_id).first()
    if not farm:
        return {"error": "Farm not found"}
        
    # 2. Fetch crop details
    crop = db.query(Crop).filter(Crop.id == crop_id).first()
    if not crop:
        return {"error": "Crop not found"}
        
    # 3. Determine season from harvest date (e.g. Rabi if harvest is Nov-Apr, Kharif otherwise)
    # Or check if there's a FarmCrop entry to pull the season from.
    farm_crop = db.query(FarmCrop).filter(FarmCrop.farm_id == farm_id, FarmCrop.crop_id == crop_id).first()
    season = farm_crop.season if farm_crop else ("Rabi" if harvest_date.month in [11, 12, 1, 2, 3, 4] else "Kharif")
    
    # 4. Use live farm-coordinate weather when available, then district normals,
    # then explicit defaults. An unavailable provider must not block prediction.
    live_weather = get_live_weather(farm.latitude, farm.longitude)
    state_key = str(farm.state).strip().upper() if farm.state else ""
    district_key = _normalize_weather_key(farm.district)
    weather_season = (
        "Kharif" if season in ("Kharif", "Autumn") else
        "Rabi" if season in ("Rabi", "Winter") else
        "Summer" if season == "Summer" else
        "Whole Year"
    )
    if live_weather is not None:
        temp = live_weather["temperature_c"]
        rainfall = live_weather["rainfall_mm"]
        source = live_weather["source"]
        note = live_weather["note"]
    else:
        weather = db.query(WeatherData).filter(
            WeatherData.state == state_key,
            WeatherData.district == district_key,
            WeatherData.season == weather_season,
        ).first()

    if live_weather is None and weather is not None:
        temp = float(weather.temperature_c if weather.temperature_c is not None else weather.temperature)
        rainfall = float(weather.rainfall_mm if weather.rainfall_mm is not None else weather.rainfall)
        source = "district_normal"
        note = "District climatological normal (IMD), not a forecast; temperature is a seasonal/state approximation."
    elif live_weather is None:
        temp = DEFAULT_TEMPERATURE_C
        rainfall = DEFAULT_RAINFALL_MM
        source = "default_fallback"
        note = "No district weather data found; default values used. Estimate is less reliable."
        logger.warning(
            "DATA-01 default weather fallback used: farm_id=%s state=%r district=%r season=%r; defaults temperature_c=%.1f rainfall_mm=%.1f",
            farm.id,
            farm.state,
            farm.district,
            season,
            temp,
            rainfall,
        )

    inputs_used = {
        "temperature_c": float(temp),
        "rainfall_mm": float(rainfall),
        "source": source,
        "note": note,
    }
    
    # 5. Call ML model inference to predict yield (tons/hectare)
    predicted_yield_val = predict_yield(
        state=farm.state,
        district=farm.district,
        season=season,
        crop=crop.crop_name,
        area_ha=cultivated_area,
        temperature_c=temp,
        rainfall_mm=rainfall
    )
    
    # 6. Calculate technically recoverable field residue using coefficients.
    # residue_ratio is gross field residue per unit crop product; recovery_factor
    # is a technical collection fraction, not a surplus-availability estimate.
    # biomass_quantity = predicted_yield * cultivated_area * residue_ratio * recovery_factor
    biomass_qty = predicted_yield_val * cultivated_area * crop.residue_ratio * crop.recovery_factor
    scale = cultivated_area * crop.residue_ratio * crop.recovery_factor

    metadata = get_model_metadata()
    if isinstance(metadata, dict) and metadata.get("model_version"):
        model_version = str(metadata["model_version"])
    else:
        model_version = "unknown (model_metadata.json missing)"
        logger.warning("DATA-02/03 model metadata missing; model_version=%r", model_version)

    yield_interval = get_yield_uncertainty(crop.crop_name, predicted_yield_val, metadata)
    if yield_interval is None:
        uncertainty = None
    else:
        lower_yield, upper_yield = yield_interval
        lower_biomass = max(0.0, lower_yield * scale)
        upper_biomass = max(0.0, upper_yield * scale)
        uncertainty = {
            "method": "holdout_residual_quantiles",
            "lower": round(float(lower_biomass), 6),
            "upper": round(float(upper_biomass), 6),
            "note": "Empirical 80% interval from held-out residuals for this crop (random 80/20 split, DES data 1997–2015). Not a guarantee; likely optimistic for future seasons. Unit: tonnes of recoverable biomass.",
        }
    
    # 7. Availability window: harvest_date to harvest_date + 45 days (calculated_estimate)
    avail_start = harvest_date
    avail_end = harvest_date + timedelta(days=45)
    
    # Save yield prediction to DB
    db_yield = YieldPrediction(
        farm_id=farm_id,
        predicted_yield=round(predicted_yield_val, 2),
        model_version=model_version
    )
    db.add(db_yield)
    db.flush()
    
    # Save biomass prediction to DB
    db_biomass = BiomassPrediction(
        farm_id=farm_id,
        biomass_quantity=round(biomass_qty, 2),
        availability_start=avail_start,
        availability_end=avail_end,
        confidence=None,
        model_version=model_version,
        inputs_used_json=json.dumps(inputs_used),
        uncertainty_json=json.dumps(uncertainty) if uncertainty is not None else None,
    )
    db.add(db_biomass)
    db.commit()
    
    return {
        "yield_prediction": db_yield,
        "biomass_prediction": db_biomass,
        "inputs_used": inputs_used,
        "uncertainty": uncertainty,
        "model_version": model_version,
    }
