"""
ml/training/train.py - BioPlan AI yield model training.
"""

import os
import sys
import hashlib
import json
import platform
from datetime import datetime, timezone
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import BaseEstimator, RegressorMixin
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor
try:
    import xgboost
    from xgboost import XGBRegressor
except Exception as exc:
    xgboost = None
    XGBRegressor = None
    XGBOOST_IMPORT_ERROR = exc
else:
    XGBOOST_IMPORT_ERROR = None
from sklearn.metrics import mean_absolute_error, root_mean_squared_error, r2_score
import joblib

FEATURE_COLUMNS = [
    "state", "district", "crop", "season",
    "area_ha", "temperature_c", "rainfall_mm",
]
TARGET_COLUMN = "yield_tons_per_ha"
RANDOM_STATE = 42


def engineer_yield_features(df: pd.DataFrame) -> pd.DataFrame:
    """Deterministic, leak-free feature normalization and engineering."""
    out = df.copy()
    out["state_norm"] = out["state"].astype(str).str.strip().str.upper()
    out["district_norm"] = out["district"].astype(str).str.strip().str.upper()
    out["state_district"] = out["state_norm"] + "__" + out["district_norm"]
    out["season_norm"] = out["season"].astype(str).str.strip()
    out["log_area_ha"] = np.log1p(np.maximum(0.0, pd.to_numeric(out["area_ha"], errors="coerce").fillna(0.0)))
    out["area_ha"] = pd.to_numeric(out["area_ha"], errors="coerce").fillna(0.0)
    out["temperature_c"] = pd.to_numeric(out["temperature_c"], errors="coerce").fillna(25.0)
    out["rainfall_mm"] = pd.to_numeric(out["rainfall_mm"], errors="coerce").fillna(500.0)
    return out


def _build_per_crop_preprocessor() -> ColumnTransformer:
    categorical_cols = ["state_norm", "district_norm", "state_district", "season_norm"]
    numerical_cols = ["area_ha", "log_area_ha", "temperature_c", "rainfall_mm"]
    return ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), categorical_cols),
            ("num", "passthrough", numerical_cols),
        ],
        remainder="drop",
    )


class PerCropRandomForestRegressor(BaseEstimator, RegressorMixin):
    """Fits an independent RandomForestRegressor pipeline per crop to avoid cross-crop target-scale distortion."""

    __module__ = "ml.training.train"

    def __init__(self, n_estimators: int = 150, min_samples_leaf: int = 2, random_state: int = RANDOM_STATE):
        self.n_estimators = n_estimators
        self.min_samples_leaf = min_samples_leaf
        self.random_state = random_state

    def fit(self, X: pd.DataFrame, y):
        X_feat = engineer_yield_features(X)
        y_arr = np.asarray(y, dtype=float)
        self.crop_models_ = {}
        for crop_name in sorted(X["crop"].astype(str).unique().tolist()):
            mask = (X["crop"].astype(str) == crop_name).to_numpy()
            pipe = Pipeline(steps=[
                ("preprocessor", _build_per_crop_preprocessor()),
                ("model", RandomForestRegressor(
                    n_estimators=self.n_estimators,
                    min_samples_leaf=self.min_samples_leaf,
                    random_state=self.random_state,
                    n_jobs=1,
                )),
            ])
            pipe.fit(X_feat.iloc[mask], y_arr[mask])
            self.crop_models_[crop_name] = pipe
        self.global_fallback_mean_ = float(np.mean(y_arr))
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        X_feat = engineer_yield_features(X)
        preds = np.full(len(X), self.global_fallback_mean_, dtype=float)
        crops = X["crop"].astype(str).to_numpy()
        for crop_name, pipe in self.crop_models_.items():
            mask = crops == crop_name
            if np.any(mask):
                preds[mask] = pipe.predict(X_feat.iloc[mask])
        return np.maximum(0.1, preds)


def build_preprocessor():
    categorical_cols = ["state", "district", "crop", "season"]
    numerical_cols = ["area_ha", "temperature_c", "rainfall_mm"]
    return ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False),
             categorical_cols)
        ],
        remainder="passthrough"
    )


def build_candidate_models(include_per_crop: bool = False, require_xgboost: bool = True):
    if require_xgboost and XGBRegressor is None:
        cause = str(XGBOOST_IMPORT_ERROR) if XGBOOST_IMPORT_ERROR is not None else "unknown import failure"
        raise RuntimeError(
            "XGBoost could not be imported; training stopped. "
            f"Cause: {cause}. Install a compatible xgboost/OpenMP runtime and retry."
        )

    preprocessor = build_preprocessor()
    candidates = {
        "Linear Regression": Pipeline(steps=[
            ("preprocessor", preprocessor),
            ("model", LinearRegression())
        ]),
        "Random Forest": Pipeline(steps=[
            ("preprocessor", build_preprocessor()),
            ("model", RandomForestRegressor(n_estimators=100, random_state=RANDOM_STATE))
        ]),
    }
    if include_per_crop:
        candidates["Per-Crop Random Forest"] = Pipeline(steps=[
            ("model", PerCropRandomForestRegressor(n_estimators=150, min_samples_leaf=2, random_state=RANDOM_STATE))
        ])
    if XGBRegressor is not None:
        candidates["XGBoost"] = Pipeline(steps=[
            ("preprocessor", build_preprocessor()),
            ("model", XGBRegressor(n_estimators=100, random_state=RANDOM_STATE, verbosity=0))
        ])
    return candidates

# ---------------------------------------------------------------------------
# DEPRECATED — TEST FIXTURE GENERATION ONLY — NOT CALLED BY main()
# ---------------------------------------------------------------------------
def generate_agricultural_data():
    """
    DEPRECATED: FOR TEST-FIXTURE GENERATION ONLY.

    This function produced the original 5,000-row synthetic dataset used
    before Prompt 01b.  It is retained here solely so that test helpers in
    tests/test_data_ingestion.py can reference a known-shape generator
    without touching production data paths.

    DO NOT call this function from main() or any production code path.
    Production training uses ml/data/processed/crop_yield_weather_processed.csv
    (empirical DES + IMD data) loaded by load_processed_data() below.
    """
    np.random.seed(42)
    num_samples = 5000

    districts = ["Ludhiana", "Amritsar", "Jalandhar", "Patiala", "Bathinda",
                 "Khanna", "Phagwara", "Samrala", "Malerkotla", "Doraha"]
    states = ["Punjab", "Haryana"]
    crops = ["Rice (Paddy)", "Wheat", "Sugarcane", "Cotton", "Maize"]
    seasons = ["Kharif", "Rabi"]

    data = []

    for i in range(num_samples):
        state = np.random.choice(states)
        district = np.random.choice(districts)
        crop = np.random.choice(crops)
        area = np.random.uniform(1.0, 50.0)
        year = np.random.randint(2015, 2026)

        if crop == "Rice (Paddy)":
            season = "Kharif"
            rainfall = np.random.normal(800.0, 150.0)
            temp = np.random.normal(30.0, 2.5)
            base_yield = 4.2
            yield_val = base_yield + (rainfall - 800.0) * 0.001 - abs(temp - 30.0) * 0.1
        elif crop == "Wheat":
            season = "Rabi"
            rainfall = np.random.normal(150.0, 40.0)
            temp = np.random.normal(18.0, 2.0)
            base_yield = 3.8
            yield_val = base_yield + (rainfall - 150.0) * 0.002 - (temp - 18.0)**2 * 0.05
        elif crop == "Sugarcane":
            season = "Kharif"
            rainfall = np.random.normal(1000.0, 200.0)
            temp = np.random.normal(28.0, 3.0)
            base_yield = 75.0
            yield_val = base_yield + (rainfall - 1000.0) * 0.015 - abs(temp - 28.0) * 0.5
        elif crop == "Cotton":
            season = "Kharif"
            rainfall = np.random.normal(450.0, 100.0)
            temp = np.random.normal(32.0, 2.0)
            base_yield = 2.1
            yield_val = base_yield + (rainfall - 450.0) * 0.0005 - (temp - 32.0)**2 * 0.03
        else:  # Maize
            season = "Kharif"
            rainfall = np.random.normal(500.0, 120.0)
            temp = np.random.normal(27.0, 3.0)
            base_yield = 3.2
            yield_val = base_yield + (rainfall - 500.0) * 0.001 - abs(temp - 27.0) * 0.05

        yield_val += np.random.normal(0.0, base_yield * 0.08)
        yield_val = max(0.1, yield_val)

        data.append({
            "state": state,
            "district": district,
            "crop": crop,
            "season": season,
            "area_ha": area,
            "temperature_c": round(temp, 1),
            "rainfall_mm": round(rainfall, 1),
            "yield_tons_per_ha": round(yield_val, 2)
        })

    return pd.DataFrame(data)
# ---------------------------------------------------------------------------
# END DEPRECATED SECTION
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# PRODUCTION DATA LOADER
# ---------------------------------------------------------------------------
DEFAULT_PROCESSED_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "data", "processed",
                 "crop_yield_weather_processed.csv")
)

def load_processed_data(processed_path: str = None) -> pd.DataFrame:
    """
    Loads the empirical, cleaned, feature-engineered dataset from
    ml/data/processed/crop_yield_weather_processed.csv.

    The processed file is produced by ml/preprocessing/feature_engineering.py
    run_pipeline() and is sourced from:
      - DES APY crop production statistics (246 k raw rows, 1997–2015)
      - IMD district rainfall normals (641 districts)

    Args:
        processed_path: Optional override. Defaults to DEFAULT_PROCESSED_PATH.

    Returns:
        pd.DataFrame with columns:
            state, district, crop, season, area_ha,
            temperature_c, rainfall_mm, yield_tons_per_ha

    Raises:
        FileNotFoundError: if the processed CSV does not exist.
        ValueError: if required columns are missing.
    """
    target = processed_path if processed_path is not None else DEFAULT_PROCESSED_PATH

    if not os.path.exists(target):
        raise FileNotFoundError(
            f"Processed training dataset not found at: {target}\n"
            "Run ml/preprocessing/feature_engineering.py (run_pipeline) first."
        )

    df = pd.read_csv(target)

    required_cols = [
        "state", "district", "crop", "season",
        "area_ha", "temperature_c", "rainfall_mm", "yield_tons_per_ha"
    ]
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        raise ValueError(
            f"Processed dataset missing required columns: {missing}"
        )

    return df


def main(processed_path: str = None, model_dir: str = None, evaluation_dir: str = None, model_filename: str = "yield_model.pkl", require_xgboost: bool = True):
    models = build_candidate_models(include_per_crop=True, require_xgboost=require_xgboost)

    model_dir = model_dir or os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "models"))
    evaluation_dir = evaluation_dir or os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "evaluation"))
    os.makedirs(model_dir, exist_ok=True)
    os.makedirs(evaluation_dir, exist_ok=True)

    print("Loading empirical crop yield dataset from ml/data/processed/ ...")
    df = load_processed_data(processed_path)
    print(f"Loaded processed dataset. Shape: {df.shape}")
    print(f"Crops: {sorted(df['crop'].unique())}")
    print(f"Yield summary — mean: {df['yield_tons_per_ha'].mean():.3f}, "
          f"std: {df['yield_tons_per_ha'].std():.3f}, "
          f"min: {df['yield_tons_per_ha'].min():.3f}, "
          f"max: {df['yield_tons_per_ha'].max():.3f}")

    # Split into features (X) and target (y)
    X = df[FEATURE_COLUMNS]
    y = df[TARGET_COLUMN]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=RANDOM_STATE
    )

    comparison_results = []
    best_r2 = -float("inf")
    best_model_name = None
    best_pipeline = None

    print(f"Training and evaluating models on {len(X_train)} train / "
          f"{len(X_test)} test samples ...")
    for name, pipeline in models.items():
        pipeline.fit(X_train, y_train)
        preds = pipeline.predict(X_test)

        mae = mean_absolute_error(y_test, preds)
        rmse = root_mean_squared_error(y_test, preds)
        r2 = r2_score(y_test, preds)

        comparison_results.append({
            "Model": name,
            "MAE": round(mae, 4),
            "RMSE": round(rmse, 4),
            "R2 Score": round(r2, 4)
        })

        print(f"  {name} — MAE: {mae:.4f}, RMSE: {rmse:.4f}, R²: {r2:.4f}")

        if r2 > best_r2:
            best_r2 = r2
            best_model_name = name
            best_pipeline = pipeline

    comparison_df = pd.DataFrame(comparison_results)
    n_train = len(X_train)
    n_test = len(X_test)

    comparison_path = os.path.join(evaluation_dir, "model_comparison.md")
    with open(comparison_path, "w", encoding="utf-8") as f:
        f.write("# Model Comparison Report\n\n")
        f.write("## Data Source\n\n")
        f.write("**Training data**: Empirical DES APY crop production statistics "
                "(1997–2015) merged with IMD district rainfall normals.\n")
        f.write("**NOT synthetic** — `generate_agricultural_data()` was retired "
                "from the production path.\n\n")
        f.write(f"Trained on **{n_train}** samples, evaluated on **{n_test}** samples "
                "(80/20 split, random_state=42).\n\n")
        f.write("## Results\n\n")
        f.write("```\n")
        f.write(comparison_df.to_string(index=False))
        f.write("\n```\n\n")
        f.write(f"**Selected Model:** {best_model_name} (R² Score: {best_r2:.4f})\n")

    model_path = os.path.join(model_dir, model_filename)
    joblib.dump(best_pipeline, model_path, compress=3)
    model_sha = hashlib.sha256(open(model_path, "rb").read()).hexdigest()

    estimator = best_pipeline.named_steps["model"]
    estimator_name = estimator.__class__.__name__
    if estimator_name == "XGBRegressor":
        algorithm_token = "xgboost"
    else:
        algorithm_token = estimator_name.lower()
    model_version = f"{algorithm_token}-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{model_sha[:8]}"

    heldout_preds = best_pipeline.predict(X_test)
    residuals = (y_test.to_numpy(dtype=float) - heldout_preds.astype(float))
    test_crops = X_test["crop"].to_numpy()

    per_crop = {}
    insufficient = []
    for crop_name in sorted(pd.unique(test_crops).tolist()):
        crop_mask = test_crops == crop_name
        crop_residuals = residuals[crop_mask]
        n_crop = int(crop_residuals.size)
        if n_crop < 30:
            insufficient.append(str(crop_name))
            continue
        actual = y_test.to_numpy(dtype=float)[crop_mask]
        predicted = heldout_preds[crop_mask]
        crop_mae = float(mean_absolute_error(actual, predicted))
        crop_rmse = float(root_mean_squared_error(actual, predicted))
        per_crop[str(crop_name)] = {
            "n": n_crop,
            "mae": round(crop_mae, 6),
            "rmse": round(crop_rmse, 6),
            "residual_q10": round(float(np.quantile(crop_residuals, 0.1)), 6),
            "residual_q90": round(float(np.quantile(crop_residuals, 0.9)), 6),
        }

    overall_mae = float(mean_absolute_error(y_test, heldout_preds))
    overall_rmse = float(root_mean_squared_error(y_test, heldout_preds))
    overall = {
        "n": int(residuals.size),
        "mae": round(overall_mae, 6),
        "rmse": round(overall_rmse, 6),
        "residual_q10": round(float(np.quantile(residuals, 0.1)), 6),
        "residual_q90": round(float(np.quantile(residuals, 0.9)), 6),
    }

    candidates = {}
    for item in comparison_results:
        candidates[item["Model"].lower().replace(" ", "_")] = {
            "mae": item["MAE"],
            "rmse": item["RMSE"],
            "r2": item["R2 Score"],
        }

    processed_target = processed_path if processed_path is not None else DEFAULT_PROCESSED_PATH
    processed_name = os.path.basename(processed_target)
    processed_hash = hashlib.sha256(open(processed_target, "rb").read()).hexdigest()
    uncertainty = {
        "method": "holdout_residual_quantiles",
        "level": 0.8,
        "quantiles": [0.1, 0.9],
        "unit": "t/ha",
        "per_crop": per_crop,
        "insufficient_data_crops": sorted(insufficient),
        "overall": overall,
    }

    metadata = {
        "model_version": model_version,
        "algorithm": estimator_name,
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "random_state": 42,
        "library_versions": {
            "python": platform.python_version(),
            "scikit-learn": sklearn.__version__,
            "xgboost": xgboost.__version__ if xgboost is not None else None,
            "pandas": pd.__version__,
            "joblib": joblib.__version__,
            "numpy": np.__version__,
        },
        "data": {
            "file_name": processed_name,
            "sha256": processed_hash,
            "rows_total": int(len(df)),
            "rows_train": n_train,
            "rows_test": n_test,
            "year_min": None,
            "year_max": None,
            "crops": sorted(df["crop"].dropna().unique().tolist()),
            "n_states": int(df["state"].nunique()),
        },
        "split": {"type": "random", "test_fraction": 0.2},
        "features": [
            "state", "district", "crop", "season",
            "area_ha", "temperature_c", "rainfall_mm",
        ],
        "target": "yield_tons_per_ha",
        "metrics_overall": {
            "mae": round(float(mean_absolute_error(y_test, heldout_preds)), 6),
            "rmse": round(float(root_mean_squared_error(y_test, heldout_preds)), 6),
            "r2": round(float(r2_score(y_test, heldout_preds)), 6),
        },
        "candidates": candidates,
        "uncertainty": uncertainty,
        "caveats": [
            "Random split can overstate performance.",
            "Temperature is a seasonal/state approximation, not observed IMD temperature.",
            "Rainfall is district normals, not season rainfall.",
            "Data ends 2015.",
        ],
    }

    metadata_path = os.path.join(model_dir, "model_metadata.json")
    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2, sort_keys=True)

    print(f"\nSaved model comparison report to {comparison_path}")
    print(f"Saved best model ({best_model_name}, R²={best_r2:.4f}) to {model_path}")
    print(f"Saved model metadata to {metadata_path}")


if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)
    from ml.training.train import main as _module_main
    _module_main(require_xgboost=False)
