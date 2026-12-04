import os
import json
import logging
import pandas as pd
import joblib
import sklearn
try:
    import xgboost
except Exception:
    xgboost = None

# Cache for the model pipeline
_model_pipeline = None
_model_metadata = None
_model_metadata_loaded = False
logger = logging.getLogger(__name__)


def _metadata_path(metadata_path=None):
    if metadata_path is not None:
        return os.path.abspath(metadata_path)
    model_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "models/yield_model.pkl"))
    return os.path.join(os.path.dirname(model_path), "model_metadata.json")


def load_model_metadata(metadata_path=None):
    path = _metadata_path(metadata_path)
    if not os.path.exists(path):
        logger.warning("Model metadata file missing: %s", path)
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            metadata = json.load(f)
        if not isinstance(metadata, dict):
            raise ValueError("metadata root must be a JSON object")
    except (json.JSONDecodeError, OSError, ValueError) as exc:
        logger.warning("Model metadata file invalid: %s (%s)", path, exc)
        return None

    library_versions = metadata.get("library_versions", {})
    installed = {
        "scikit-learn": sklearn.__version__,
    }
    if xgboost is not None:
        installed["xgboost"] = xgboost.__version__
    mismatches = []
    for name, installed_version in installed.items():
        recorded = library_versions.get(name)
        if recorded is not None and str(recorded) != str(installed_version):
            mismatches.append(f"{name}: metadata={recorded}, installed={installed_version}")
    if mismatches:
        logger.warning("Model library version mismatch; " + "; ".join(mismatches))
    return metadata


def get_model_metadata(metadata_path=None):
    global _model_metadata, _model_metadata_loaded
    if _model_metadata_loaded:
        return _model_metadata
    _model_metadata = load_model_metadata(metadata_path)
    _model_metadata_loaded = True
    return _model_metadata

def get_model():
    global _model_pipeline
    if _model_pipeline is None:
        model_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "models/yield_model.pkl"))
        if not os.path.exists(model_path):
            raise FileNotFoundError(f"Trained ML model not found at: {model_path}. Please run train.py first.")
        get_model_metadata()
        _model_pipeline = joblib.load(model_path)
    return _model_pipeline

DEFAULT_TEMPERATURE_C = 25.0
DEFAULT_RAINFALL_MM = 500.0


def predict_yield(state: str, district: str, season: str, crop: str, area_ha: float, temperature_c: float = None, rainfall_mm: float = None) -> float:
    """
    Predicts the crop yield in tons/hectare using the trained ML model pipeline.
    """
    if temperature_c is None or rainfall_mm is None:
        raise ValueError("temperature_c and rainfall_mm must be supplied explicitly")
    model = get_model()

    effective_season = season
    if crop == "Sugarcane" and str(season).strip() in ("Rabi", "Summer"):
        # 78% of empirical Sugarcane records use "Whole Year"; "Rabi" (13 rows) and "Summer" (2 rows)
        # are sparse outliers caused by harvest-month heuristics.
        effective_season = "Whole Year"

    # Construct input dataframe matching the exact columns of the training set
    input_data = pd.DataFrame([{
        "state": state,
        "district": district,
        "crop": crop,
        "season": effective_season,
        "area_ha": float(area_ha),
        "temperature_c": float(temperature_c),
        "rainfall_mm": float(rainfall_mm)
    }])
    
    # Run the scikit-learn pipeline (preprocessor + model regressor)
    prediction = model.predict(input_data)
    
    # Return predicted yield, forcing it to be positive
    return float(max(0.1, prediction[0]))


def get_yield_uncertainty(crop: str, predicted_yield: float, metadata=None):
    if metadata is None:
        return None
    uncertainty = metadata.get("uncertainty")
    if not isinstance(uncertainty, dict):
        return None
    if crop in uncertainty.get("insufficient_data_crops", []):
        return None

    crop_name = crop
    if crop_name == "Rice":
        crop_name = "Rice (Paddy)"
    elif crop_name == "Cotton(lint)":
        crop_name = "Cotton"
    per_crop = uncertainty.get("per_crop", {})
    stats = per_crop.get(crop_name)
    if not isinstance(stats, dict):
        return None
    lower = max(0.0, float(predicted_yield) + float(stats["residual_q10"]))
    upper = max(0.0, float(predicted_yield) + float(stats["residual_q90"]))
    return lower, upper
