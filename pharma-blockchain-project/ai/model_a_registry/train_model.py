"""Train Module A for NMRA registry verification.

This script uses only genuine NMRA records and unsupervised learning.
It engineers a small set of numeric features from the cleaned registry data,
fits an IsolationForest, saves the trained artifacts, and prints a quick
sanity-check summary of the detected anomalies.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler


# Project-relative paths keep the script easy to run from the repo root.
BASE_DIR = Path(__file__).resolve().parents[1]
CLEAN_PATH = BASE_DIR / "data" / "nmra_clean.csv"
MODEL_PATH = BASE_DIR / "model_a_registry" / "model_a.pkl"
SCALER_PATH = BASE_DIR / "model_a_registry" / "model_a_scaler.pkl"
ENCODER_PATH = BASE_DIR / "model_a_registry" / "model_a_feature_encoders.pkl"

FEATURE_COLUMNS = [
    "manufacturer_country_frequency",
    "regno_format_valid",
    "validation_is_full",
    "brand_manufacturer_pair_frequency",
]
REGNO_PATTERN = r"^M\d+$"


def normalize_text(value: Any) -> str:
    """Convert a value to a clean, upper-case string for feature building."""
    if value is None:
        return ""
    text = str(value).strip().upper()
    return " ".join(text.split())


def normalize_column_name(name: str) -> str:
    """Standardize a raw header so the script can use stable column names."""
    return " ".join(str(name).strip().upper().rstrip(".").split())


def load_clean_data() -> pd.DataFrame:
    """Load the cleaned NMRA dataset produced in Part 4."""
    if not CLEAN_PATH.exists():
        raise FileNotFoundError(f"Cleaned dataset not found: {CLEAN_PATH}")

    df = pd.read_csv(CLEAN_PATH, dtype=str)
    df.columns = [normalize_column_name(column) for column in df.columns]
    return df


def prepare_training_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Keep only the core columns needed for Module A feature engineering."""
    required_columns = ["BRAND", "MANUFACTURE", "COUNTRY", "REG.NO", "VALIDATION"]
    missing_columns = [column for column in required_columns if column not in df.columns]
    if missing_columns:
        raise KeyError(f"Missing required columns in cleaned NMRA data: {missing_columns}")

    frame = df[required_columns].copy()
    for column in required_columns:
        frame[column] = frame[column].fillna("").map(normalize_text)

    frame = frame[frame["REG.NO"] != ""].copy()
    return frame


def fit_frequency_maps(df: pd.DataFrame) -> dict[str, dict[tuple[str, str], int]]:
    """Learn how often useful pairings appear in the genuine registry data.

    Rare pairings are not automatically fraudulent, but they are exactly the
    kind of unusual pattern that an unsupervised detector should learn to score.
    """
    manufacturer_country = (
        df.groupby(["MANUFACTURE", "COUNTRY"]).size().to_dict()
    )
    brand_manufacturer = (
        df.groupby(["BRAND", "MANUFACTURE"]).size().to_dict()
    )

    return {
        "manufacturer_country_frequency": manufacturer_country,
        "brand_manufacturer_pair_frequency": brand_manufacturer,
    }


def build_feature_frame(
    df: pd.DataFrame,
    feature_maps: dict[str, dict[tuple[str, str], int]],
) -> pd.DataFrame:
    """Convert core registry fields into numeric features for the model."""
    features = pd.DataFrame(index=df.index)

    features["manufacturer_country_frequency"] = [
        feature_maps["manufacturer_country_frequency"].get((manufacturer, country), 0)
        for manufacturer, country in zip(df["MANUFACTURE"], df["COUNTRY"])
    ]
    features["brand_manufacturer_pair_frequency"] = [
        feature_maps["brand_manufacturer_pair_frequency"].get((brand, manufacturer), 0)
        for brand, manufacturer in zip(df["BRAND"], df["MANUFACTURE"])
    ]
    features["regno_format_valid"] = df["REG.NO"].str.match(REGNO_PATTERN).astype(int)
    features["validation_is_full"] = (df["VALIDATION"] == "FULL").astype(int)

    return features[FEATURE_COLUMNS].astype(float)


def save_artifacts(model: IsolationForest, scaler: StandardScaler, feature_maps: dict[str, dict[tuple[str, str], int]]) -> None:
    """Persist the model and its fitted preprocessing pieces with joblib."""
    joblib.dump(model, MODEL_PATH)
    joblib.dump(scaler, SCALER_PATH)
    joblib.dump(
        {
            "feature_maps": feature_maps,
            "feature_columns": FEATURE_COLUMNS,
            "regno_pattern": REGNO_PATTERN,
        },
        ENCODER_PATH,
    )


@lru_cache(maxsize=1)
def load_artifacts() -> tuple[IsolationForest, StandardScaler, dict[str, Any]]:
    """Load the saved artifacts once so inference stays simple and fast."""
    model = joblib.load(MODEL_PATH)
    scaler = joblib.load(SCALER_PATH)
    encoders = joblib.load(ENCODER_PATH)
    return model, scaler, encoders


def check_entry(entry_dict: dict[str, Any]) -> dict[str, Any]:
    """Score one incoming drug record and return a simple human-readable result.

    The function returns a dictionary so later code can use both the label and
    the score without re-running the model.
    """
    model, scaler, encoders = load_artifacts()
    normalized_entry = {normalize_column_name(key): normalize_text(value) for key, value in entry_dict.items()}

    required_columns = ["BRAND", "MANUFACTURE", "COUNTRY", "REG.NO", "VALIDATION"]
    missing_columns = [column for column in required_columns if column not in normalized_entry]
    if missing_columns:
        raise KeyError(f"Missing required fields for inference: {missing_columns}")

    entry_frame = pd.DataFrame([normalized_entry], columns=required_columns)
    feature_frame = build_feature_frame(entry_frame, encoders["feature_maps"])
    scaled_features = scaler.transform(feature_frame)

    prediction = int(model.predict(scaled_features)[0])
    decision_score = float(model.decision_function(scaled_features)[0])

    if prediction == 1:
        result = "Genuine"
        confidence = min(100.0, max(0.0, 50.0 + (decision_score * 100.0)))
    else:
        result = "Unusual"
        confidence = min(100.0, max(0.0, 50.0 - (decision_score * 100.0)))

    return {
        "result": result,
        "anomaly_score": decision_score,
        "confidence": round(confidence, 2),
    }


def train_model() -> None:
    """Train the IsolationForest using only real registry records.

    Contamination is set to 0.05, which is a conservative starting point for a
    genuine-only registry dataset: it lets the model flag a small minority of
    records as unusual without assuming the data contains a large fraud rate.
    """
    raw_df = load_clean_data()
    training_df = prepare_training_frame(raw_df)
    feature_maps = fit_frequency_maps(training_df)
    feature_frame = build_feature_frame(training_df, feature_maps)

    scaler = StandardScaler()
    scaled_features = scaler.fit_transform(feature_frame)

    model = IsolationForest(
        n_estimators=200,
        contamination=0.05,
        random_state=42,
    )
    model.fit(scaled_features)

    save_artifacts(model, scaler, feature_maps)

    predictions = model.predict(scaled_features)
    scores = model.decision_function(scaled_features)
    anomaly_mask = predictions == -1
    anomaly_count = int(anomaly_mask.sum())
    total_count = int(len(training_df))

    print("\n=== MODEL A TRAINING SUMMARY ===")
    print(f"Total records: {total_count}")
    print(f"Flagged as anomalies: {anomaly_count}")
    print(f"Anomaly rate: {anomaly_count / total_count:.2%}")
    print(f"Contamination setting: 0.05 (conservative for genuine-only data)")

    examples = training_df.loc[anomaly_mask].copy()
    examples["anomaly_score"] = scores[anomaly_mask]
    print("\nFive example flagged entries:")
    if examples.empty:
        print("No anomalies were flagged on the training data.")
    else:
        display_columns = ["BRAND", "MANUFACTURE", "COUNTRY", "REG.NO", "VALIDATION", "anomaly_score"]
        print(examples[display_columns].head(5).to_string(index=False))

    print(f"\nSaved model to: {MODEL_PATH}")
    print(f"Saved scaler to: {SCALER_PATH}")
    print(f"Saved feature maps to: {ENCODER_PATH}")


if __name__ == "__main__":
    train_model()
