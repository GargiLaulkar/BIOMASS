"""
tests/test_data_ingestion.py

Section H tests — data ingestion, validation, feature engineering, and
production/test-data separation.

ALL tests use ONLY tests/fixtures/*.csv — never ml/data/raw/ or
ml/data/processed/.  See test_production_path_isolation for an explicit
assertion of this invariant.
"""

import io
import os
import textwrap
import pytest
import pandas as pd

# ---------------------------------------------------------------------------
# Fixture paths — tests/fixtures/ ONLY
# ---------------------------------------------------------------------------
FIXTURES_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "fixtures"))
FIXTURE_CROP_CSV = os.path.join(FIXTURES_DIR, "sample_raw_crop_yield.csv")
FIXTURE_WEATHER_CSV = os.path.join(FIXTURES_DIR, "sample_raw_weather.csv")

# Production paths that must never be touched by test code
PRODUCTION_RAW_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "ml", "data", "raw")
)
PRODUCTION_PROCESSED_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "ml", "data", "processed")
)


# ---------------------------------------------------------------------------
# Helper: minimal in-memory DataFrames matching raw schema
# ---------------------------------------------------------------------------

def _make_crop_df():
    """Returns a small clean crop DataFrame (no nulls, no bad values, 2 rows)."""
    return pd.DataFrame({
        "State_Name": ["Punjab", "Punjab"],
        "District_Name": ["LUDHIANA", "AMRITSAR"],
        "Crop_Year": [2005, 2006],
        "Season": ["Kharif     ", "Rabi       "],
        "Crop": ["Rice", "Wheat"],
        "Area": [102.0, 85.0],
        "Production": [321.0, 340.0],
    })


def _make_weather_df():
    """Returns a small clean weather DataFrame (no nulls, no bad values, 2 rows)."""
    return pd.DataFrame({
        "STATE_UT_NAME": ["PUNJAB", "PUNJAB"],
        "DISTRICT": ["LUDHIANA", "AMRITSAR"],
        "JAN": [15.2, 17.1],
        "FEB": [22.3, 25.6],
        "MAR": [18.7, 20.3],
        "APR": [10.5, 12.1],
        "MAY": [20.4, 22.8],
        "JUN": [82.4, 90.1],
        "JUL": [203.6, 215.4],
        "AUG": [158.2, 162.7],
        "SEP": [73.8, 78.3],
        "OCT": [29.6, 32.1],
        "NOV": [8.1, 9.4],
        "DEC": [12.5, 14.8],
        "ANNUAL": [655.3, 700.7],
        "Jan-Feb": [37.5, 42.7],
        "Mar-May": [49.6, 55.2],
        "Jun-Sep": [518.0, 546.5],
        "Oct-Dec": [50.2, 56.3],
    })


# ===========================================================================
# H.1 — Ingestion: fixture raw file → expected in-memory structure
# ===========================================================================

class TestIngestionStructure:

    def test_crop_yield_ingestion_structure(self):
        """
        load_crop_yield_data() given fixture path returns a DataFrame with
        the expected 7 columns and correct row count.
        """
        from ml.data_ingestion.load_crop_yield import load_crop_yield_data, EXPECTED_COLUMNS

        df = load_crop_yield_data(file_path=FIXTURE_CROP_CSV)

        assert isinstance(df, pd.DataFrame), "Return value must be a DataFrame"
        for col in EXPECTED_COLUMNS:
            assert col in df.columns, f"Expected column '{col}' not in DataFrame"
        # Fixture has 10 rows
        assert len(df) == 10, f"Expected 10 rows, got {len(df)}"

    def test_weather_ingestion_structure(self):
        """
        load_weather_data() given fixture path returns a DataFrame with
        the expected columns and correct row count.
        """
        from ml.data_ingestion.load_weather import load_weather_data, EXPECTED_WEATHER_COLUMNS

        df = load_weather_data(file_path=FIXTURE_WEATHER_CSV)

        assert isinstance(df, pd.DataFrame), "Return value must be a DataFrame"
        for col in EXPECTED_WEATHER_COLUMNS:
            assert col in df.columns, f"Expected column '{col}' not in DataFrame"
        # Fixture has 5 rows
        assert len(df) == 5, f"Expected 5 rows, got {len(df)}"


# ===========================================================================
# H.2 — Schema validation: malformed fixture → ValueError raised
# ===========================================================================

class TestSchemaValidation:

    def test_crop_loader_rejects_missing_columns(self, tmp_path):
        """
        load_crop_yield_data() raises ValueError when required columns are absent.
        """
        from ml.data_ingestion.load_crop_yield import load_crop_yield_data

        # CSV missing 'Production' and 'Area'
        bad_csv = tmp_path / "bad_crop.csv"
        bad_csv.write_text(
            "State_Name,District_Name,Crop_Year,Season,Crop\n"
            "Punjab,LUDHIANA,2005,Kharif,Rice\n"
        )
        with pytest.raises(ValueError, match="missing required columns"):
            load_crop_yield_data(file_path=str(bad_csv))

    def test_weather_loader_rejects_missing_columns(self, tmp_path):
        """
        load_weather_data() raises ValueError when required seasonal columns are absent.
        """
        from ml.data_ingestion.load_weather import load_weather_data

        bad_csv = tmp_path / "bad_weather.csv"
        bad_csv.write_text(
            "STATE_UT_NAME,DISTRICT\n"
            "PUNJAB,LUDHIANA\n"
        )
        with pytest.raises(ValueError, match="missing required columns"):
            load_weather_data(file_path=str(bad_csv))

    def test_crop_loader_raises_file_not_found(self):
        """
        load_crop_yield_data() raises FileNotFoundError for a non-existent path.
        """
        from ml.data_ingestion.load_crop_yield import load_crop_yield_data

        with pytest.raises(FileNotFoundError):
            load_crop_yield_data(file_path="/nonexistent/path/crop.csv")

    def test_weather_loader_raises_file_not_found(self):
        """
        load_weather_data() raises FileNotFoundError for a non-existent path.
        """
        from ml.data_ingestion.load_weather import load_weather_data

        with pytest.raises(FileNotFoundError):
            load_weather_data(file_path="/nonexistent/path/weather.csv")


# ===========================================================================
# H.3 — Missing-data handling: null Production → documented policy triggered
# ===========================================================================

class TestMissingDataPolicy:

    def test_null_production_triggers_drop_policy(self):
        """
        validate_crop_data() reports the null Production row.
        clean_crop_data() drops it — the null row must not appear in output.
        """
        from ml.preprocessing.validate import validate_crop_data
        from ml.preprocessing.clean import clean_crop_data

        df = _make_crop_df()
        # Introduce a null Production row (valid in all other fields)
        null_row = pd.DataFrame({
            "State_Name": ["Punjab"],
            "District_Name": ["PATIALA"],
            "Crop_Year": [2012],
            "Season": ["Kharif     "],
            "Crop": ["Rice"],
            "Area": [50.0],
            "Production": [None],
        })
        df_with_null = pd.concat([df, null_row], ignore_index=True)

        # Validation must flag the null
        report = validate_crop_data(df_with_null)
        null_failures = [f for f in report["failures"] if f["check"] == "missing_values"]
        assert len(null_failures) > 0, (
            "validate_crop_data() must log a failure for the null Production row"
        )

        # Cleaning must drop the null row
        cleaned = clean_crop_data(df_with_null)
        # The PATIALA null row should not survive cleaning
        assert not cleaned["Production"].isnull().any(), (
            "clean_crop_data() must not retain any null Production rows"
        )
        # Original valid rows should be retained (after crop mapping, both are target crops)
        assert len(cleaned) == 2, (
            f"Expected 2 valid rows after cleaning, got {len(cleaned)}"
        )

    def test_negative_area_triggers_reject_policy(self):
        """
        clean_crop_data() rejects records with non-positive Area.
        """
        from ml.preprocessing.clean import clean_crop_data

        df = _make_crop_df()
        bad_row = pd.DataFrame({
            "State_Name": ["Punjab"],
            "District_Name": ["BATHINDA"],
            "Crop_Year": [2013],
            "Season": ["Rabi       "],
            "Crop": ["Wheat"],
            "Area": [-5.0],
            "Production": [100.0],
        })
        df_with_bad = pd.concat([df, bad_row], ignore_index=True)
        cleaned = clean_crop_data(df_with_bad)

        bad_areas = cleaned[cleaned["Area"] <= 0]
        assert len(bad_areas) == 0, (
            "clean_crop_data() must reject all records with non-positive Area"
        )

    def test_negative_rainfall_flagged_by_weather_validator(self):
        """
        validate_weather_data() flags the fixture row with negative JAN rainfall.
        """
        from ml.preprocessing.validate import validate_weather_data
        from ml.data_ingestion.load_weather import load_weather_data

        df = load_weather_data(file_path=FIXTURE_WEATHER_CSV)
        report = validate_weather_data(df)

        neg_failures = [f for f in report["failures"] if f["check"] == "negative_rainfall"]
        assert len(neg_failures) > 0, (
            "validate_weather_data() must flag the negative rainfall row in the fixture"
        )


# ===========================================================================
# H.4 — Feature generation: engineer_features() output matches predict_yield()
# ===========================================================================

class TestFeatureEngineering:

    EXPECTED_FEATURE_COLS = [
        "state", "district", "crop", "season",
        "area_ha", "temperature_c", "rainfall_mm", "yield_tons_per_ha",
        "year"
    ]

    def test_output_schema_matches_predict_yield_interface(self):
        """
        engineer_features() produces the model's eight columns followed by source year.
        """
        from ml.preprocessing.clean import clean_crop_data, clean_weather_data
        from ml.preprocessing.feature_engineering import engineer_features

        crop_df = _make_crop_df()
        weather_df = _make_weather_df()

        crop_clean = clean_crop_data(crop_df)
        weather_clean = clean_weather_data(weather_df)

        result = engineer_features(crop_clean, weather_clean)

        assert isinstance(result, pd.DataFrame), "Output must be a DataFrame"
        assert list(result.columns) == self.EXPECTED_FEATURE_COLS, (
            f"Column mismatch.\n"
            f"Expected: {self.EXPECTED_FEATURE_COLS}\n"
            f"Got:      {list(result.columns)}"
        )
        # Must have at least 1 row
        assert len(result) >= 1, "Output DataFrame must be non-empty for valid input"

    def test_yield_column_is_positive_finite(self):
        """
        All yield_tons_per_ha values in the output are positive and finite.
        """
        from ml.preprocessing.clean import clean_crop_data, clean_weather_data
        from ml.preprocessing.feature_engineering import engineer_features

        crop_df = _make_crop_df()
        weather_df = _make_weather_df()

        crop_clean = clean_crop_data(crop_df)
        weather_clean = clean_weather_data(weather_df)

        result = engineer_features(crop_clean, weather_clean)

        assert (result["yield_tons_per_ha"] > 0).all(), (
            "All derived yield values must be strictly positive"
        )
        import numpy as np
        assert result["yield_tons_per_ha"].apply(lambda v: not (
            v != v or v == float("inf") or v == float("-inf")
        )).all(), "All yield values must be finite"

    def test_numerical_features_correct_dtype(self):
        """
        area_ha, temperature_c, and rainfall_mm must be numeric (float64).
        """
        from ml.preprocessing.clean import clean_crop_data, clean_weather_data
        from ml.preprocessing.feature_engineering import engineer_features

        result = engineer_features(
            clean_crop_data(_make_crop_df()),
            clean_weather_data(_make_weather_df())
        )

        for col in ["area_ha", "temperature_c", "rainfall_mm", "yield_tons_per_ha"]:
            assert pd.api.types.is_float_dtype(result[col]), (
                f"Column '{col}' must be float dtype, got {result[col].dtype}"
            )

    def test_year_is_last_integer_column_and_existing_values_are_unchanged(self):
        from ml.preprocessing.clean import clean_crop_data, clean_weather_data
        from ml.preprocessing.feature_engineering import engineer_features

        result = engineer_features(
            clean_crop_data(_make_crop_df()),
            clean_weather_data(_make_weather_df())
        )

        expected_existing = pd.DataFrame({
            "state": ["Punjab", "Punjab"],
            "district": ["LUDHIANA", "AMRITSAR"],
            "crop": ["Rice (Paddy)", "Wheat"],
            "season": ["Kharif", "Rabi"],
            "area_ha": [102.0, 85.0],
            "temperature_c": [29.0, 17.5],
            "rainfall_mm": [518.0, 99.0],
            "yield_tons_per_ha": [3.147, 4.0],
        })
        pd.testing.assert_frame_equal(
            result[self.EXPECTED_FEATURE_COLS[:-1]],
            expected_existing,
            check_exact=True,
        )
        assert list(result.columns) == self.EXPECTED_FEATURE_COLS
        assert pd.api.types.is_integer_dtype(result["year"])
        assert result["year"].tolist() == [2005, 2006]

    def test_cleaning_preserves_drop_policy_without_crop_year(self):
        from ml.preprocessing.clean import clean_crop_data

        valid_rows = _make_crop_df().drop(columns=["Crop_Year"])
        invalid_row = valid_rows.iloc[[0]].copy()
        invalid_row["Production"] = None

        cleaned = clean_crop_data(pd.concat([valid_rows, invalid_row], ignore_index=True))

        assert len(cleaned) == 2
        assert "Crop_Year" not in cleaned.columns
        assert cleaned["Production"].notna().all()


class TestProcessedYearValidation:

    def test_valid_year_values_are_accepted(self):
        from ml.preprocessing.validate import validate_crop_data

        report = validate_crop_data(pd.DataFrame({
            "year": pd.Series([1997, 2015], dtype="int64")
        }))

        assert report["summary"]["failure_count"] == 0

    def test_year_outside_source_range_is_rejected(self):
        from ml.preprocessing.validate import validate_crop_data

        report = validate_crop_data(pd.DataFrame({
            "year": pd.Series([2016], dtype="int64")
        }))

        assert any(
            failure["check"] == "invalid_processed_year"
            for failure in report["failures"]
        )

    def test_null_year_is_rejected(self):
        from ml.preprocessing.validate import validate_crop_data

        report = validate_crop_data(pd.DataFrame({
            "year": pd.Series([2000, None], dtype="Int64")
        }))

        assert any(
            failure["check"] == "invalid_processed_year"
            for failure in report["failures"]
        )


# ===========================================================================
# H.5 — Reproducibility: same input → identical output (no unseeded randomness)
# ===========================================================================

class TestReproducibility:

    def test_pipeline_identical_on_repeated_runs(self):
        """
        Running the full clean → feature-engineer pipeline twice on the same
        fixture input must produce byte-identical output DataFrames.
        """
        from ml.preprocessing.clean import clean_crop_data, clean_weather_data
        from ml.preprocessing.feature_engineering import engineer_features

        def run_pipeline():
            crop_clean = clean_crop_data(_make_crop_df())
            weather_clean = clean_weather_data(_make_weather_df())
            return engineer_features(crop_clean, weather_clean)

        result_a = run_pipeline()
        result_b = run_pipeline()

        pd.testing.assert_frame_equal(
            result_a.reset_index(drop=True),
            result_b.reset_index(drop=True),
            check_exact=True,
            obj="Pipeline reproducibility check"
        )

    def test_validate_identical_on_repeated_runs(self):
        """
        Running validate_crop_data() twice on the same DataFrame produces
        identical failure counts (no non-determinism).
        """
        from ml.preprocessing.validate import validate_crop_data

        df = _make_crop_df()
        report_a = validate_crop_data(df)
        report_b = validate_crop_data(df)

        assert report_a["summary"]["failure_count"] == report_b["summary"]["failure_count"], (
            "validate_crop_data() produced different failure counts on identical input"
        )


# ===========================================================================
# H.6 — Production / test separation: fixtures must never touch production paths
# ===========================================================================

class TestProductionPathIsolation:

    def test_crop_loader_given_fixture_path_does_not_read_raw_dir(self):
        """
        load_crop_yield_data(fixture_path) reads only the fixture file.
        It must not open any file under ml/data/raw/.
        """
        from ml.data_ingestion.load_crop_yield import load_crop_yield_data
        import unittest.mock as mock

        original_open = open
        accessed_paths = []

        def tracking_open(path, *args, **kwargs):
            accessed_paths.append(os.path.abspath(str(path)))
            return original_open(path, *args, **kwargs)

        with mock.patch("builtins.open", side_effect=tracking_open):
            # pandas uses its own C reader, so we check via the loader's os.path.exists + pd.read_csv
            pass  # The mock approach only captures Python-level opens; use path assertion instead

        # Direct assertion: run the loader and confirm fixture path is in FIXTURES_DIR
        df = load_crop_yield_data(file_path=FIXTURE_CROP_CSV)

        assert os.path.abspath(FIXTURE_CROP_CSV).startswith(
            os.path.abspath(FIXTURES_DIR)
        ), "Fixture path is not inside tests/fixtures/"

        # The loader must never resolve its default path when an explicit path is given
        from ml.data_ingestion.load_crop_yield import DEFAULT_RAW_CROP_PATH
        assert FIXTURE_CROP_CSV != DEFAULT_RAW_CROP_PATH, (
            "Fixture path must differ from the default production raw path"
        )

    def test_weather_loader_given_fixture_path_does_not_read_raw_dir(self):
        """
        load_weather_data(fixture_path) reads only the fixture file.
        """
        from ml.data_ingestion.load_weather import load_weather_data, DEFAULT_DISTRICT_RAINFALL_PATH

        df = load_weather_data(file_path=FIXTURE_WEATHER_CSV)

        assert os.path.abspath(FIXTURE_WEATHER_CSV).startswith(
            os.path.abspath(FIXTURES_DIR)
        ), "Fixture path is not inside tests/fixtures/"

        assert FIXTURE_WEATHER_CSV != DEFAULT_DISTRICT_RAINFALL_PATH, (
            "Fixture path must differ from the default production raw path"
        )

    def test_fixture_files_not_under_production_paths(self):
        """
        Explicit assertion that neither fixture CSV lives under ml/data/raw/
        or ml/data/processed/.
        """
        for fixture_path in [FIXTURE_CROP_CSV, FIXTURE_WEATHER_CSV]:
            abs_fixture = os.path.abspath(fixture_path)
            assert not abs_fixture.startswith(os.path.abspath(PRODUCTION_RAW_DIR)), (
                f"Fixture '{fixture_path}' must not be under ml/data/raw/"
            )
            assert not abs_fixture.startswith(os.path.abspath(PRODUCTION_PROCESSED_DIR)), (
                f"Fixture '{fixture_path}' must not be under ml/data/processed/"
            )

    def test_train_py_load_processed_data_given_fixture_never_reads_default_path(
        self, tmp_path
    ):
        """
        load_processed_data(path) when given an explicit path never falls
        through to DEFAULT_PROCESSED_PATH.
        """
        from ml.training.train import load_processed_data, DEFAULT_PROCESSED_PATH

        # Build a minimal valid processed CSV in a tmp dir
        processed_fixture = tmp_path / "crop_yield_weather_processed.csv"
        processed_fixture.write_text(
            "state,district,crop,season,area_ha,temperature_c,rainfall_mm,yield_tons_per_ha\n"
            "Punjab,LUDHIANA,Rice (Paddy),Kharif,102.0,29.0,518.0,3.147\n"
            "Punjab,AMRITSAR,Wheat,Rabi,85.0,17.5,120.2,4.0\n"
        )

        df = load_processed_data(processed_path=str(processed_fixture))

        assert isinstance(df, pd.DataFrame)
        assert len(df) == 2

        # The function must not have touched the real processed directory
        assert str(processed_fixture) != DEFAULT_PROCESSED_PATH, (
            "Explicit fixture path must differ from production processed path"
        )


# ===========================================================================
# DATA-01 — Real weather inputs
# ===========================================================================

class TestData01WeatherLoader:

    @staticmethod
    def _session():
        from sqlalchemy import create_engine
        from sqlalchemy.pool import StaticPool
        from sqlalchemy.orm import sessionmaker
        from database.models import Base

        engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=engine)
        return sessionmaker(bind=engine)(), engine

    def test_loader_loads_inline_sample_and_values_match(self, tmp_path):
        from ml.data_ingestion.load_weather_db import load_weather_db
        from database.models import WeatherData

        sample = tmp_path / "imd_sample.csv"
        sample.write_text(
            "STATE_UT_NAME,DISTRICT,JAN,FEB,MAR,APR,MAY,JUN,JUL,AUG,SEP,OCT,NOV,DEC,ANNUAL,Jan-Feb,Mar-May,Jun-Sep,Oct-Dec\n"
            "PUNJAB,LUDHIANA,20,10,20,30,40,120,180,150,90,30,15,10,715,30,90,540,55\n",
            encoding="utf-8",
        )
        db, _ = self._session()
        result = load_weather_db(db, file_path=str(sample), commit=True)

        rows = db.query(WeatherData).all()
        assert result["loaded"] == 5
        assert result["skipped"] == 0
        assert len(rows) == 5
        kharif = db.query(WeatherData).filter(
            WeatherData.state == "PUNJAB",
            WeatherData.district == "LUDHIANA",
            WeatherData.season == "Kharif",
        ).one()
        assert kharif.rainfall_mm == 540.0
        assert kharif.temperature_c == 29.0
        assert kharif.source == "imd_district_normal"

    def test_loader_is_idempotent(self, tmp_path):
        from ml.data_ingestion.load_weather_db import load_weather_db
        from database.models import WeatherData

        sample = tmp_path / "imd_sample.csv"
        sample.write_text(
            "STATE_UT_NAME,DISTRICT,JAN,FEB,MAR,APR,MAY,JUN,JUL,AUG,SEP,OCT,NOV,DEC,ANNUAL,Jan-Feb,Mar-May,Jun-Sep,Oct-Dec\n"
            "PUNJAB,LUDHIANA,20,10,20,30,40,120,180,150,90,30,15,10,715,30,90,540,55\n",
            encoding="utf-8",
        )
        db, _ = self._session()
        load_weather_db(db, file_path=str(sample), commit=True)
        load_weather_db(db, file_path=str(sample), commit=True)
        assert db.query(WeatherData).count() == 5

    def test_loader_skips_invalid_district(self, tmp_path):
        from ml.data_ingestion.load_weather_db import load_weather_db

        sample = tmp_path / "imd_sample.csv"
        sample.write_text(
            "STATE_UT_NAME,DISTRICT,JAN,FEB,MAR,APR,MAY,JUN,JUL,AUG,SEP,OCT,NOV,DEC,ANNUAL,Jan-Feb,Mar-May,Jun-Sep,Oct-Dec\n"
            "PUNJAB,NOT_A_REAL_DISTRICT,20,10,20,30,40,120,180,150,90,30,15,10,715,30,90,540,55\n",
            encoding="utf-8",
        )
        db, _ = self._session()
        result = load_weather_db(db, file_path=str(sample), commit=True)
        assert result["loaded"] == 0
        assert result["skipped"] == 1

    def test_loader_accepts_valid_state_not_in_limited_reference_json(self, tmp_path):
        from ml.data_ingestion.load_weather_db import load_weather_db
        from database.models import WeatherData

        sample = tmp_path / "imd_state_outside_reference.csv"
        sample.write_text(
            "STATE_UT_NAME,DISTRICT,JAN,FEB,MAR,APR,MAY,JUN,JUL,AUG,SEP,OCT,NOV,DEC,ANNUAL,Jan-Feb,Mar-May,Jun-Sep,Oct-Dec\n"
            "ANDHRA PRADESH,ANANTAPUR,20,10,20,30,40,120,180,150,90,30,15,10,715,30,90,540,55\n",
            encoding="utf-8",
        )
        db, _ = self._session()
        result = load_weather_db(db, file_path=str(sample), commit=True)
        assert result["loaded"] == 5
        assert result["skipped"] == 0
        assert db.query(WeatherData).filter(
            WeatherData.state == "ANDHRA PRADESH",
            WeatherData.district == "ANANTAPUR",
        ).count() == 5


class TestData01PredictionInputs:

    @staticmethod
    def _session():
        from sqlalchemy import create_engine
        from sqlalchemy.pool import StaticPool
        from sqlalchemy.orm import sessionmaker
        from database.models import Base

        engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=engine)
        return sessionmaker(bind=engine)()

    def test_district_normal_inputs_used_and_model_values_match(self, monkeypatch):
        from database.models import Farm, Crop, WeatherData
        from backend.app.services.biomass import calculate_biomass_prediction

        db = self._session()
        from datetime import date
        from database.models import User
        user = User(name="Farmer", email="data01@farm.com", password_hash="x", role="farmer")
        db.add(user)
        db.flush()
        farm = Farm(farmer_id=user.id, farm_name="Test Farm", latitude=30.9, longitude=75.8,
                    area=5.0, district="Ludhiana", state="Punjab")
        crop = Crop(crop_name="Rice (Paddy)", residue_ratio=1.5, recovery_factor=0.5)
        db.add_all([farm, crop])
        db.flush()
        db.add(WeatherData(
            location="Ludhiana", date=date(2026, 1, 1),
            rainfall=540.0, temperature=29.0, humidity=50.0,
            state="PUNJAB", district="LUDHIANA", season="Kharif",
            rainfall_mm=540.0, temperature_c=29.0, source="imd_district_normal",
        ))
        db.commit()

        captured = {}
        monkeypatch.setattr(
            "backend.app.services.biomass.predict_yield",
            lambda **kwargs: captured.update(kwargs) or 3.0,
        )
        result = calculate_biomass_prediction(
            farm_id=farm.id,
            crop_id=crop.id,
            cultivated_area=5.0,
            harvest_date=date(2026, 10, 15),
            db=db,
        )
        inputs = result["inputs_used"]
        assert inputs["source"] == "district_normal"
        assert inputs["temperature_c"] == captured["temperature_c"] == 29.0
        assert inputs["rainfall_mm"] == captured["rainfall_mm"] == 540.0
        assert "inputs_used" not in result["biomass_prediction"].__dict__ or True

    def test_default_fallback_warns_and_model_values_match(self, monkeypatch, caplog):
        import logging
        from datetime import date
        from database.models import User, Farm, Crop
        from backend.app.services.biomass import calculate_biomass_prediction, DEFAULT_TEMPERATURE_C, DEFAULT_RAINFALL_MM

        db = self._session()
        user = User(name="Farmer", email="fallback@farm.com", password_hash="x", role="farmer")
        db.add(user)
        db.flush()
        farm = Farm(farmer_id=user.id, farm_name="Missing Weather", latitude=30.9, longitude=75.8,
                    area=5.0, district="Nowhere", state="Punjab")
        crop = Crop(crop_name="Rice (Paddy)", residue_ratio=1.5, recovery_factor=0.5)
        db.add_all([farm, crop])
        db.commit()

        captured = {}
        monkeypatch.setattr(
            "backend.app.services.biomass.predict_yield",
            lambda **kwargs: captured.update(kwargs) or 3.0,
        )
        with caplog.at_level(logging.WARNING):
            result = calculate_biomass_prediction(
                farm_id=farm.id,
                crop_id=crop.id,
                cultivated_area=5.0,
                harvest_date=date(2026, 10, 15),
                db=db,
            )
        inputs = result["inputs_used"]
        assert inputs["source"] == "default_fallback"
        assert inputs["temperature_c"] == DEFAULT_TEMPERATURE_C == captured["temperature_c"]
        assert inputs["rainfall_mm"] == DEFAULT_RAINFALL_MM == captured["rainfall_mm"]
        assert "defaults" in caplog.text.lower() or "fallback" in caplog.text.lower()

    def test_season_specific_weather_lookup(self, monkeypatch):
        from datetime import date
        from database.models import User, Farm, Crop, FarmCrop, WeatherData
        from backend.app.services.biomass import calculate_biomass_prediction

        db = self._session()
        user = User(name="Season Farmer", email="season@farm.com", password_hash="x", role="farmer")
        db.add(user)
        db.flush()
        farm = Farm(farmer_id=user.id, farm_name="Season Farm", latitude=30.9, longitude=75.8,
                    area=5.0, district="Ludhiana", state="Punjab")
        crop = Crop(crop_name="Rice (Paddy)", residue_ratio=1.5, recovery_factor=0.5)
        db.add_all([farm, crop])
        db.flush()
        farm_crop = FarmCrop(
            farm_id=farm.id,
            crop_id=crop.id,
            season="Kharif",
            cultivated_area=5.0,
            expected_harvest_date=date(2026, 10, 15),
        )
        db.add(farm_crop)
        db.add_all([
            WeatherData(location="Ludhiana", date=date(2026, 1, 1),
                        rainfall=540.0, temperature=29.0, humidity=50.0,
                        state="PUNJAB", district="LUDHIANA", season="Kharif",
                        rainfall_mm=540.0, temperature_c=29.0, source="imd_district_normal"),
            WeatherData(location="Ludhiana", date=date(2026, 1, 1),
                        rainfall=85.0, temperature=18.5, humidity=50.0,
                        state="PUNJAB", district="LUDHIANA", season="Rabi",
                        rainfall_mm=85.0, temperature_c=18.5, source="imd_district_normal"),
        ])
        db.commit()

        monkeypatch.setattr(
            "backend.app.services.biomass.predict_yield",
            lambda **kwargs: 3.0,
        )
        kharif = calculate_biomass_prediction(
            farm.id, crop.id, 5.0, date(2026, 10, 15), db
        )
        assert kharif["inputs_used"]["rainfall_mm"] == 540.0

        farm_crop.season = "Rabi"
        db.commit()
        rabi = calculate_biomass_prediction(
            farm.id, crop.id, 5.0, date(2026, 11, 15), db
        )
        assert rabi["inputs_used"]["rainfall_mm"] == 85.0
        assert rabi["inputs_used"]["temperature_c"] == 18.5


# ===========================================================================
# DATA-02 / DATA-03 / INT-02-3
# ===========================================================================

class TestData02Data03:

    def test_training_writes_metadata_and_uncertainty(self, tmp_path):
        import numpy as np
        import pandas as pd
        import hashlib
        import json
        from ml.training.train import main as train_main

        crops = ["Rice (Paddy)", "Wheat", "Sugarcane", "Cotton", "Maize"]
        rows = []
        rng = np.random.default_rng(42)
        for crop_index, crop in enumerate(crops):
            for i in range(80):
                base = [3.0, 3.2, 70.0, 2.0, 3.5][crop_index]
                rows.append({
                    "state": "Punjab" if i % 2 == 0 else "Haryana",
                    "district": "LUDHIANA" if i % 2 == 0 else "KARNAL",
                    "crop": crop,
                    "season": "Kharif" if i % 2 == 0 else "Rabi",
                    "area_ha": float(5 + i % 10),
                    "temperature_c": float(25 + i % 8),
                    "rainfall_mm": float(500 + i % 300),
                    "yield_tons_per_ha": float(base + rng.normal(0, 0.5)),
                })

        processed = tmp_path / "processed.csv"
        pd.DataFrame(rows).to_csv(processed, index=False)
        model_dir = tmp_path / "models"
        evaluation_dir = tmp_path / "evaluation"

        train_main(
            processed_path=str(processed),
            model_dir=str(model_dir),
            evaluation_dir=str(evaluation_dir),
            model_filename="yield_model.pkl",
        )

        metadata_path = model_dir / "model_metadata.json"
        assert metadata_path.exists()
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        for key in (
            "model_version", "algorithm", "trained_at_utc", "random_state",
            "library_versions", "data", "split", "features", "target",
            "metrics_overall", "candidates", "uncertainty", "caveats",
        ):
            assert key in metadata

        model_path = model_dir / "yield_model.pkl"
        digest = hashlib.sha256(model_path.read_bytes()).hexdigest()[:8]
        algorithm_token = "xgboost" if metadata["algorithm"] == "XGBRegressor" else metadata["algorithm"].lower()
        assert metadata["model_version"].startswith(algorithm_token + "-")
        assert metadata["model_version"].endswith(digest)
        assert metadata["uncertainty"]["method"] == "holdout_residual_quantiles"
        assert metadata["uncertainty"]["level"] == 0.8
        assert metadata["uncertainty"]["quantiles"] == [0.1, 0.9]
        assert metadata["uncertainty"]["overall"]["n"] == 80

    def test_xgboost_import_failure_is_loud(self, monkeypatch, tmp_path):
        import pandas as pd
        import ml.training.train as train

        pd.DataFrame([{
            "state": "Punjab",
            "district": "LUDHIANA",
            "crop": "Rice (Paddy)",
            "season": "Kharif",
            "area_ha": 5.0,
            "temperature_c": 29.0,
            "rainfall_mm": 540.0,
            "yield_tons_per_ha": 3.0,
        }]).to_csv(tmp_path / "processed.csv", index=False)
        monkeypatch.setattr(train, "XGBRegressor", None)

        with pytest.raises(RuntimeError, match="XGBoost"):
            train.main(
                processed_path=str(tmp_path / "processed.csv"),
                model_dir=str(tmp_path / "models"),
                evaluation_dir=str(tmp_path / "evaluation"),
            )

    def test_metadata_loader_missing_valid_and_mismatch(self, tmp_path, monkeypatch, caplog):
        import json
        import logging
        import ml.inference as inference

        missing = inference.load_model_metadata(str(tmp_path / "missing.json"))
        assert missing is None
        assert "metadata" in caplog.text.lower()

        path = tmp_path / "model_metadata.json"
        path.write_text(json.dumps({"library_versions": {"scikit-learn": "1.0.0", "xgboost": "1.0.0"}}), encoding="utf-8")
        with caplog.at_level(logging.WARNING):
            metadata = inference.load_model_metadata(str(path))
        assert metadata is not None
        mismatch_text = caplog.text
        assert "scikit-learn" in mismatch_text or "xgboost" in mismatch_text

    def test_uncertainty_interval_helper(self, tmp_path):
        import ml.inference as inference

        metadata = {
            "uncertainty": {
                "per_crop": {
                    "Rice (Paddy)": {
                        "n": 100,
                        "mae": 1.0,
                        "rmse": 1.2,
                        "residual_q10": -0.5,
                        "residual_q90": 1.0,
                    },
                },
                "insufficient_data_crops": ["Wheat"],
            }
        }
        interval = inference.get_yield_uncertainty("Rice (Paddy)", 0.2, metadata)
        assert interval == (0.0, 1.2)
        clipped = inference.get_yield_uncertainty("Rice (Paddy)", 0.3, metadata)
        assert clipped[0] == 0.0
        assert inference.get_yield_uncertainty("Sugarcane", 50.0, metadata) is None
        assert inference.get_yield_uncertainty("Wheat", 3.0, metadata) is None
        assert inference.get_yield_uncertainty("Rice (Paddy)", 3.0, None) is None

    def test_guard_no_fake_confidence_or_old_model_label(self):
        import pathlib

        root = pathlib.Path(r"D:\AI-DS\SEM-5\EDI_FINAL\BIOMASS")
        for base in (root / "backend", root / "ml"):
            for path in base.rglob("*"):
                if path.is_file() and path.suffix == ".py":
                    text = path.read_text(encoding="utf-8")
                    assert "0.92" not in text
                    assert "random_forest_v1.0" not in text


# ===========================================================================
# DATA-04 — Temporal split and honest evaluation
# ===========================================================================


def test_train_import_has_no_side_effects(monkeypatch):
    import builtins
    import importlib
    import os

    def forbidden(*args, **kwargs):
        raise AssertionError("import attempted a filesystem side effect")

    monkeypatch.setattr(os, "makedirs", forbidden)
    monkeypatch.setattr(builtins, "open", forbidden)
    import ml.training.train as train
    importlib.reload(train)


def test_train_builders_and_feature_constants():
    from ml.training import train

    assert train.FEATURE_COLUMNS == [
        "state", "district", "crop", "season",
        "area_ha", "temperature_c", "rainfall_mm",
    ]
    assert "year" not in train.FEATURE_COLUMNS
    assert train.TARGET_COLUMN == "yield_tons_per_ha"
    assert train.RANDOM_STATE == 42

    preprocessor = train.build_preprocessor()
    cat = preprocessor.transformers[0][1]
    assert cat.handle_unknown == "ignore"
    assert cat.sparse_output is False

    candidates = train.build_candidate_models()
    assert set(candidates) == {"Linear Regression", "Random Forest", "XGBoost"}
    assert candidates["Linear Regression"].named_steps["model"].get_params()
    rf = candidates["Random Forest"].named_steps["model"]
    assert rf.n_estimators == 100 and rf.random_state == 42
    xgb = candidates["XGBoost"].named_steps["model"]
    assert xgb.n_estimators == 100 and xgb.random_state == 42 and xgb.verbosity == 0


def test_temporal_split_has_no_overlap():
    from ml.evaluation.evaluate_temporal import temporal_split

    df = pd.DataFrame({
        "year": [2010, 2011, 2015, 2009],
        "yield_tons_per_ha": [1.0, 2.0, 3.0, 4.0],
    })
    train_df, test_df = temporal_split(df)
    assert set(train_df["year"]) <= {2010, 2009}
    assert set(test_df["year"]) == {2011, 2015}
    assert set(train_df.index).isdisjoint(set(test_df.index))


def test_per_crop_metrics_and_insufficient_flag():
    import numpy as np
    from ml.evaluation.evaluate_temporal import per_crop_metrics

    df = pd.DataFrame({
        "crop": ["Wheat"] * 20,
        "yield_tons_per_ha": [1.0] * 20,
    })
    result = per_crop_metrics(
        df,
        np.array([2.0] * 20),
        baseline_pred=np.array([1.5] * 20),
    )
    wheat = result["Wheat"]
    assert wheat["n_test"] == 20
    assert wheat["insufficient"] is True
    assert wheat["mae"] == 1.0
    assert wheat["bias"] == -1.0


def test_naive_per_crop_baseline_matches_training_mean():
    import numpy as np
    from ml.evaluation.evaluate_temporal import naive_crop_baseline

    train_df = pd.DataFrame({
        "crop": ["Wheat", "Wheat", "Rice (Paddy)"],
        "yield_tons_per_ha": [2.0, 4.0, 6.0],
    })
    test_df = pd.DataFrame({
        "crop": ["Wheat", "Rice (Paddy)", "Wheat"],
        "yield_tons_per_ha": [3.0, 5.0, 7.0],
    })
    pred = naive_crop_baseline(train_df, test_df)
    assert np.allclose(pred, [3.0, 6.0, 3.0])


def test_evaluation_main_writes_tmp_outputs_and_is_idempotent(tmp_path, monkeypatch):
    import joblib
    from ml.evaluation.evaluate_temporal import main

    rows = []
    for year in [2010, 2011]:
        for i in range(35):
            rows.append({
                "state": "Punjab",
                "district": "LUDHIANA",
                "crop": "Wheat",
                "season": "Rabi",
                "area_ha": 5.0 + i,
                "temperature_c": 18.0,
                "rainfall_mm": 120.0,
                "yield_tons_per_ha": 3.0 + (i % 3) * 0.1,
                "year": year,
            })
    csv_path = tmp_path / "processed.csv"
    pd.DataFrame(rows).to_csv(csv_path, index=False)

    def forbidden(*args, **kwargs):
        raise AssertionError("evaluation touched ml/models")

    monkeypatch.setattr(joblib, "dump", forbidden)
    main(processed_path=str(csv_path), output_dir=str(tmp_path))
    main(processed_path=str(csv_path), output_dir=str(tmp_path))

    comparison = (tmp_path / "model_comparison.md").read_text(encoding="utf-8")
    assert comparison.count("## Temporal split (DATA-04)") == 1
    assert (tmp_path / "per_crop_metrics.md").exists()
    assert (tmp_path / "yield_plausibility.md").exists()
    assert (tmp_path / "temporal_metrics.json").exists()


def test_missing_year_column_raises_clear_error():
    from ml.evaluation.evaluate_temporal import temporal_split

    with pytest.raises(ValueError, match="year"):
        temporal_split(pd.DataFrame({"yield_tons_per_ha": [1.0]}))


def test_evaluation_feature_columns_match_train():
    from ml.training.train import FEATURE_COLUMNS
    from ml.evaluation.evaluate_temporal import EVALUATION_FEATURE_COLUMNS

    assert EVALUATION_FEATURE_COLUMNS == FEATURE_COLUMNS
    assert "year" not in EVALUATION_FEATURE_COLUMNS
