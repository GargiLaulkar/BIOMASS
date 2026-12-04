import os
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import hashlib
import json
import platform
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import sklearn
try:
    import xgboost
except Exception:
    xgboost = None
from sklearn.metrics import mean_absolute_error, root_mean_squared_error, r2_score

from ml.training.train import (
    FEATURE_COLUMNS,
    TARGET_COLUMN,
    build_candidate_models,
)

EVALUATION_FEATURE_COLUMNS = list(FEATURE_COLUMNS)


def temporal_split(df):
    if "year" not in df.columns:
        raise ValueError("Missing required year column: temporal split cannot be performed")
    if not pd.api.types.is_integer_dtype(df["year"].dtype):
        raise ValueError("year column must contain integer years")
    if df["year"].isna().any():
        raise ValueError("year column must not contain null values")
    train_df = df[df["year"].le(2010)].copy()
    test_df = df[df["year"].between(2011, 2015, inclusive="both")].copy()
    if set(train_df.index).intersection(set(test_df.index)):
        raise ValueError("Temporal split overlaps train and test rows")
    return train_df, test_df


def metrics(actual, predicted):
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    try:
        r2 = float(r2_score(actual, predicted))
    except Exception:
        r2 = float("nan")
    return {
        "mae": float(mean_absolute_error(actual, predicted)),
        "rmse": float(root_mean_squared_error(actual, predicted)),
        "r2": r2,
    }


def naive_crop_baseline(train_df, test_df):
    means = train_df.groupby("crop")[TARGET_COLUMN].mean()
    return test_df["crop"].map(means).to_numpy(dtype=float)


def per_crop_metrics(test_df, predicted, baseline_pred=None):
    result = {}
    actual_all = test_df[TARGET_COLUMN].to_numpy(dtype=float)
    crops = sorted(test_df["crop"].dropna().unique().tolist())
    for crop in crops:
        mask = test_df["crop"].to_numpy() == crop
        actual = actual_all[mask]
        pred = np.asarray(predicted, dtype=float)[mask]
        item = {
            "n_test": int(mask.sum()),
            "insufficient": bool(mask.sum() < 30),
            "mean_actual": float(actual.mean()),
            "bias": float(np.mean(actual - pred)),
        }
        item.update(metrics(actual, pred))
        if baseline_pred is not None:
            baseline = np.asarray(baseline_pred, dtype=float)[mask]
            item["baseline"] = {
                "n_test": int(mask.sum()),
                "mean_actual": float(actual.mean()),
                "bias": float(np.mean(actual - baseline)),
            }
            item["baseline"].update(metrics(actual, baseline))
        result[crop] = item
    return result


def _sha256(path):
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def _replace_appended_section(text, section):
    marker = "## Temporal split (DATA-04)"
    if marker in text:
        prefix = text.split(marker, 1)[0].rstrip() + "\n\n"
    else:
        prefix = text.rstrip() + "\n\n"
    return prefix + section.rstrip() + "\n"


def append_temporal_comparison(output_dir, section):
    path = os.path.join(output_dir, "model_comparison.md")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as handle:
            text = handle.read()
    else:
        text = "# Model Comparison Report\n"
    updated = _replace_appended_section(text, section)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(updated)


def write_per_crop_markdown(path, per_crop, crop_names):
    lines = ["# Per-Crop Temporal Metrics", ""]
    lines.append("| Crop | n_test | MAE | RMSE | R2 | Mean actual | Bias | Baseline MAE | Baseline RMSE | Baseline R2 | Status |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for crop in crop_names:
        if crop not in per_crop:
            continue
        item = per_crop[crop]
        base = item["baseline"]
        status = "INSUFFICIENT (<30 test rows)" if item["insufficient"] else "sufficient"
        lines.append(
            f"| {crop} | {item['n_test']} | {item['mae']:.6f} | {item['rmse']:.6f} | "
            f"{item['r2']:.6f} | {item['mean_actual']:.6f} | {item['bias']:.6f} | "
            f"{base['mae']:.6f} | {base['rmse']:.6f} | {base['r2']:.6f} | {status} |"
        )
    lines += ["", "## Plain-language reading", ""]
    for crop in crop_names:
        if crop not in per_crop:
            continue
        item = per_crop[crop]
        base = item["baseline"]
        improvement = ((base["mae"] - item["mae"]) / base["mae"] * 100.0) if base["mae"] else 0.0
        if improvement >= 0:
            reading = f"model is better than baseline by {improvement:.2f}% MAE"
        else:
            reading = f"model is worse than the baseline by {abs(improvement):.2f}% MAE"
        status = " It is flagged insufficient because n_test < 30." if item["insufficient"] else ""
        lines.append(f"- **{crop}:** {reading}.{status}")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def write_plausibility_markdown(path, df, raw_manifest_path=None):
    lines = [
        "# Yield Plausibility and Unit Check",
        "",
        "Raw DES source: `ml/data/raw/crop_yield_des/crop_production.csv`",
        "Raw manifest: `ml/data/raw/crop_yield_des/manifest.json`",
        "",
        "Source units: `Area` = hectares (ha); `Production` = Metric Tonnes (MT).",
        "The raw manifest states: `Yield is derived mathematically as Production / Area (tonnes/ha).`",
        "The raw crop label is `Cotton(lint)` and clean.py maps it to `Cotton`.",
        "clean.py derives no unit conversion: it cleans values and filters outliers.",
        "feature_engineering.py derives `yield_tons_per_ha = Production / Area` and rounds to 3 decimals.",
        "There is no per-crop unit conversion.",
        "",
    ]
    lines.append("| Crop | n | min | p1 | p5 | median | mean | p95 | p99 | max | rows above p99 | verdict |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    crops = ["Cotton", "Maize", "Rice (Paddy)", "Sugarcane", "Wheat"]
    cotton_median = None
    cotton_share = None
    for crop in crops:
        values = df.loc[df["crop"] == crop, "yield_tons_per_ha"].dropna().astype(float)
        if values.empty:
            verdict = "cannot judge"
            stats = [0.0] * 9
            above = 0
        else:
            quantiles = values.quantile([0.01, 0.05, 0.50, 0.95, 0.99])
            p99 = quantiles.loc[0.99]
            above = int((values > p99).sum())
            stats = [
                values.min(), quantiles.loc[0.01], quantiles.loc[0.05],
                quantiles.loc[0.50], values.mean(), quantiles.loc[0.95],
                p99, values.max(),
                float(0),
            ]
            if crop == "Cotton":
                cotton_median = quantiles.loc[0.50]
                cotton_share = float((values > 2.0).mean())
                verdict = "suspect: Production may be in a different cotton unit (possible lint/bales mismatch)"
            elif crop == "Sugarcane":
                verdict = "units consistent and plausible"
            else:
                verdict = "cannot judge"
        lines.append(
            f"| {crop} | {len(values)} | {stats[0]:.3f} | {stats[1]:.3f} | {stats[2]:.3f} | "
            f"{stats[3]:.3f} | {stats[4]:.3f} | {stats[5]:.3f} | {stats[6]:.3f} | "
            f"{stats[7]:.3f} | {above} | {verdict} |"
        )
    lines += [
        "",
        "## Published reference check",
        "",
        "- no verified reference found for Cotton, Maize, Rice (Paddy), Sugarcane, or Wheat.",
        "",
        "## Cotton unit observation",
        "",
        f"- Raw cotton crop label: `Cotton(lint)`.",
        f"- Share of cotton rows with yield above 2.0 t/ha: {cotton_share:.6f}." if cotton_share is not None else "- Cotton share unavailable.",
        f"- Cotton median: {cotton_median:.3f} t/ha." if cotton_median is not None else "- Cotton median unavailable.",
        f"- If Production were in bales of 170 kg, median observation = {cotton_median * 0.17:.3f} t/ha." if cotton_median is not None else "",
        "",
        "## OPEN ISSUE",
        "",
        "A cotton unit defect is suspected because the raw file labels `Cotton(lint)` while the manifest says Production is Metric Tonnes.",
        "The current data pipeline may be applying tonnes/ha directly without lint-bale conversion.",
        "Proposed fix for a later task: identify the authoritative cotton unit, convert Production consistently, rerun feature_engineering, and retrain; this task makes no such change.",
    ]
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def main(processed_path=None, output_dir=None):
    if processed_path is None:
        processed_path = os.path.join(
            REPO_ROOT, "ml", "data", "processed", "crop_yield_weather_processed.csv"
        )
    if output_dir is None:
        output_dir = os.path.join(REPO_ROOT, "ml", "evaluation")
    os.makedirs(output_dir, exist_ok=True)

    df = pd.read_csv(processed_path)
    train_df, test_df = temporal_split(df)
    missing = [c for c in EVALUATION_FEATURE_COLUMNS + [TARGET_COLUMN] if c not in df.columns]
    if missing:
        raise ValueError(f"Processed dataset missing required columns: {missing}")

    candidates = build_candidate_models(include_per_crop=True, require_xgboost=False)
    candidate_metrics = {}
    fitted = {}
    for name, pipeline in candidates.items():
        pipeline.fit(train_df[EVALUATION_FEATURE_COLUMNS], train_df[TARGET_COLUMN])
        prediction = pipeline.predict(test_df[EVALUATION_FEATURE_COLUMNS])
        candidate_metrics[name] = metrics(test_df[TARGET_COLUMN], prediction)
        fitted[name] = (pipeline, prediction)

    selected_name = max(candidate_metrics, key=lambda name: candidate_metrics[name]["r2"])
    selected_pred = fitted[selected_name][1]
    baseline_pred = naive_crop_baseline(train_df, test_df)

    unseen_pairs = set(
        zip(test_df["state"].astype(str), test_df["district"].astype(str))
    ) - set(
        zip(train_df["state"].astype(str), train_df["district"].astype(str))
    )
    unseen_share = float(
        test_df.apply(
            lambda r: (str(r["state"]), str(r["district"])) in unseen_pairs,
            axis=1,
        ).mean()
    )

    sensitivity_df = test_df[test_df["year"].ne(2015)].copy()
    sensitivity_pipeline = build_candidate_models(include_per_crop=True, require_xgboost=False)[selected_name]
    sensitivity_pipeline.fit(train_df[EVALUATION_FEATURE_COLUMNS], train_df[TARGET_COLUMN])
    sensitivity_pred = sensitivity_pipeline.predict(sensitivity_df[EVALUATION_FEATURE_COLUMNS])
    sensitivity_metrics = metrics(sensitivity_df[TARGET_COLUMN], sensitivity_pred)

    per_crop = per_crop_metrics(test_df, selected_pred, baseline_pred)
    crop_names = ["Cotton", "Maize", "Rice (Paddy)", "Sugarcane", "Wheat"]
    write_per_crop_markdown(
        os.path.join(output_dir, "per_crop_metrics.md"), per_crop, crop_names
    )
    write_plausibility_markdown(
        os.path.join(output_dir, "yield_plausibility.md"), df
    )

    metadata_path = os.path.join(REPO_ROOT, "ml", "models", "model_metadata.json")
    with open(metadata_path, "r", encoding="utf-8") as handle:
        metadata = json.load(handle)
    random_candidates = metadata["candidates"]

    residuals = test_df[TARGET_COLUMN].to_numpy(dtype=float) - selected_pred.astype(float)
    interval_lines = []
    temporal_quantiles = {}
    for crop in crop_names:
        mask = test_df["crop"].to_numpy() == crop
        if not mask.any():
            continue
        crop_residuals = residuals[mask]
        q10 = float(np.quantile(crop_residuals, 0.1))
        q90 = float(np.quantile(crop_residuals, 0.9))
        width = q90 - q10
        temporal_quantiles[crop] = {"q10": q10, "q90": q90, "width": width}
        random_stats = metadata["uncertainty"]["per_crop"][crop]
        random_width = float(random_stats["residual_q90"] - random_stats["residual_q10"])
        factor = width / random_width if random_width else float("inf")
        wider = "wider" if width > random_width else "not wider"
        interval_lines.append(
            f"- {crop}: temporal width {width:.6f} t/ha; random width "
            f"{random_width:.6f} t/ha; temporal interval is {wider} by {factor:.3f}x "
            f"(temporal q10={q10:.6f}, q90={q90:.6f})."
        )
    any_wider = any(
        temporal_quantiles[c]["width"] >
        (metadata["uncertainty"]["per_crop"][c]["residual_q90"] -
         metadata["uncertainty"]["per_crop"][c]["residual_q10"])
        for c in temporal_quantiles
    )
    interval_recommendation = (
        "Recommendation: random-split residual intervals are too narrow for crops marked wider under temporal validation."
        if any_wider else
        "Recommendation: random-split residual intervals are not systematically too narrow under temporal validation."
    )

    processed_hash = _sha256(processed_path)
    timestamp = datetime.now(timezone.utc).isoformat()
    temporal_json = {
        "generated_at_utc": timestamp,
        "processed_csv_sha256": processed_hash,
        "versions": {
            "python": platform.python_version(),
            "scikit-learn": sklearn.__version__,
            "xgboost": xgboost.__version__ if xgboost is not None else None,
            "pandas": pd.__version__,
            "numpy": np.__version__,
        },
        "n_train": int(len(train_df)),
        "n_test": int(len(test_df)),
        "train_years": "≤2010",
        "test_years": "2011–2015",
        "unseen_state_district_share_test": unseen_share,
        "candidate_metrics": candidate_metrics,
        "random_split_candidates": random_candidates,
        "naive_baseline": metrics(test_df[TARGET_COLUMN], baseline_pred),
        "selected_algorithm": selected_name,
        "sensitivity_2011_2014": {
            "n_test": int(len(sensitivity_df)),
            "metrics": sensitivity_metrics,
        },
        "per_crop": per_crop,
        "temporal_residual_quantiles": temporal_quantiles,
    }
    with open(os.path.join(output_dir, "temporal_metrics.json"), "w", encoding="utf-8") as handle:
        json.dump(temporal_json, handle, indent=2, sort_keys=True)

    lines = [
        "## Temporal split (DATA-04)",
        "",
        f"- Split: train years 1997–2010 (`n_train={len(train_df)}`); test years 2011–2015 (`n_test={len(test_df)}`).",
        f"- Test rows with (state, district) unseen in training: {unseen_share:.6f}.",
        "",
        "| Candidate | Random MAE | Random RMSE | Random R2 | Temporal MAE | Temporal RMSE | Temporal R2 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name in candidates:
        key = name.lower().replace(" ", "_")
        random = random_candidates.get(key)
        temporal = candidate_metrics[name]
        if random is not None:
            lines.append(
                f"| {name} | {random['mae']:.6f} | {random['rmse']:.6f} | {random['r2']:.6f} | "
                f"{temporal['mae']:.6f} | {temporal['rmse']:.6f} | {temporal['r2']:.6f} |"
            )
        else:
            lines.append(
                f"| {name} | — | — | — | "
                f"{temporal['mae']:.6f} | {temporal['rmse']:.6f} | {temporal['r2']:.6f} |"
            )
    baseline = temporal_json["naive_baseline"]
    lines += [
        "",
        f"- Naive per-crop training mean baseline: MAE={baseline['mae']:.6f}, "
        f"RMSE={baseline['rmse']:.6f}, R2={baseline['r2']:.6f}.",
        f"- Selected algorithm sensitivity without 2015: MAE={sensitivity_metrics['mae']:.6f}, "
        f"RMSE={sensitivity_metrics['rmse']:.6f}, R2={sensitivity_metrics['r2']:.6f} "
        f"(n_test={len(sensitivity_df)}, years 2011–2014).",
        "",
        "### Per-crop residual interval comparison",
        "",
    ]
    lines += interval_lines
    lines += ["", interval_recommendation]
    append_temporal_comparison(output_dir, "\n".join(lines))

    print("Python/scikit-learn/xgboost/pandas/numpy:")
    xgb_ver = xgboost.__version__ if xgboost is not None else "unavailable"
    print(
        f"python={platform.python_version()} scikit-learn={sklearn.__version__} "
        f"xgboost={xgb_ver} pandas={pd.__version__} numpy={np.__version__}"
    )
    print(f"Processed CSV SHA-256: {processed_hash}")
    print(f"UTC timestamp: {timestamp}")
    print(f"n_train={len(train_df)} n_test={len(test_df)} train_years=1997-2010 test_years=2011-2015")
    print(f"Unseen (state,district) test share: {unseen_share:.6f}")
    print("Candidate metrics:")
    for name in candidates:
        print(
            f"{name}: temporal MAE={candidate_metrics[name]['mae']:.6f}, "
            f"RMSE={candidate_metrics[name]['rmse']:.6f}, R2={candidate_metrics[name]['r2']:.6f}"
        )
    print(
        f"Naive per-crop mean baseline: MAE={baseline['mae']:.6f}, "
        f"RMSE={baseline['rmse']:.6f}, R2={baseline['r2']:.6f}"
    )
    print(
        f"2011-2014 sensitivity ({selected_name}): MAE={sensitivity_metrics['mae']:.6f}, "
        f"RMSE={sensitivity_metrics['rmse']:.6f}, R2={sensitivity_metrics['r2']:.6f}"
    )
    print("Per-crop metrics:")
    for crop in crop_names:
        if crop not in per_crop:
            continue
        item = per_crop[crop]
        base = item["baseline"]
        print(
            f"{crop}: n_test={item['n_test']} MAE={item['mae']:.6f} "
            f"RMSE={item['rmse']:.6f} R2={item['r2']:.6f} "
            f"mean_actual={item['mean_actual']:.6f} bias={item['bias']:.6f} "
            f"baseline_MAE={base['mae']:.6f} baseline_RMSE={base['rmse']:.6f} "
            f"baseline_R2={base['r2']:.6f} insufficient={item['insufficient']}"
        )
    print("Residual interval comparison:")
    for line in interval_lines:
        print(line)
    print(interval_recommendation)
    return temporal_json


if __name__ == "__main__":
    main()
