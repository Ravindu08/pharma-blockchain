"""Train Module B transaction anomaly detection on honest real-world data.

This model is trained on the cleaned transaction dataset built from a mix of
ARCOS-derived shipment records and real local pharmacy transaction records.
The goal is to learn normal movement patterns and flag unusual transactions
without using any synthetic fraud labels.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler


# Project-relative paths keep the script easy to run from the repository root.
BASE_DIR = Path(__file__).resolve().parents[1]
CLEAN_PATH = BASE_DIR / "data" / "transactions_clean.csv"
MODEL_PATH = BASE_DIR / "model_b_transactions" / "model_b.pkl"
SCALER_PATH = BASE_DIR / "model_b_transactions" / "model_b_scaler.pkl"
METADATA_PATH = BASE_DIR / "model_b_transactions" / "model_b_metadata.pkl"

FEATURE_COLUMNS = [
    "QUANTITY",
    "DAYS_SINCE_PRODUCTION",
    "QUANTITY_ZSCORE",
    "DAYS_SINCE_LAST_TRANSACTION",
    "QUANTITY_PER_DAY_RATIO",
]


def normalize_column_name(name: str) -> str:
    """Standardize a column name so the script can use stable keys."""
    return " ".join(str(name).strip().upper().rstrip(".").split())


def normalize_text(value: Any) -> str:
    """Convert values to a clean upper-case string for inference convenience."""
    if value is None:
        return ""
    text = str(value).strip().upper()
    return " ".join(text.split())


def load_clean_data() -> pd.DataFrame:
    """Load the processed transaction dataset created in Part 6."""
    if not CLEAN_PATH.exists():
        raise FileNotFoundError(f"Processed transaction dataset not found: {CLEAN_PATH}")

    df = pd.read_csv(CLEAN_PATH)
    df.columns = [normalize_column_name(column) for column in df.columns]
    return df


def prepare_feature_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Pick the numeric columns used to train the IsolationForest."""
    missing_columns = [column for column in FEATURE_COLUMNS if column not in df.columns]
    if missing_columns:
        raise KeyError(f"Missing required feature columns: {missing_columns}")

    feature_frame = df[FEATURE_COLUMNS].copy()
    for column in FEATURE_COLUMNS:
        feature_frame[column] = pd.to_numeric(feature_frame[column], errors="coerce")

    # Fill any accidental missing values with the column median so the model
    # can still train on a mostly complete dataset.
    for column in FEATURE_COLUMNS:
        feature_frame[column] = feature_frame[column].fillna(feature_frame[column].median())

    return feature_frame.astype(float)


def save_artifacts(model: IsolationForest, scaler: StandardScaler) -> None:
    """Persist the model and preprocessing objects for later inference."""
    joblib.dump(model, MODEL_PATH)
    joblib.dump(scaler, SCALER_PATH)
    joblib.dump({"feature_columns": FEATURE_COLUMNS}, METADATA_PATH)


@lru_cache(maxsize=1)
def load_artifacts() -> tuple[IsolationForest, StandardScaler, dict[str, Any]]:
    """Load the saved model artifacts once so inference is fast and simple."""
    model = joblib.load(MODEL_PATH)
    scaler = joblib.load(SCALER_PATH)
    metadata = joblib.load(METADATA_PATH)
    return model, scaler, metadata


def build_single_row_frame(transaction_dict: dict[str, Any], metadata: dict[str, Any]) -> pd.DataFrame:
    """Turn one transaction dictionary into the same feature layout used for training."""
    normalized = {normalize_column_name(key): value for key, value in transaction_dict.items()}

    # This helper expects the already-engineered transaction fields from Part 6.
    # If the caller only has raw fields, the data prep step should run first.
    feature_row: dict[str, float] = {}
    for column in metadata["feature_columns"]:
        if column not in normalized:
            raise KeyError(f"Missing required field for inference: {column}")
        feature_row[column] = float(normalized[column])

    return pd.DataFrame([feature_row], columns=metadata["feature_columns"])


def check_transaction(transaction_dict: dict[str, Any]) -> dict[str, Any]:
    """Score one transaction and return a simple human-readable result.

    The return value includes the label and anomaly score so later code can make
    a yes/no decision while still keeping the model output visible.
    """
    model, scaler, metadata = load_artifacts()
    feature_frame = build_single_row_frame(transaction_dict, metadata)
    scaled_features = scaler.transform(feature_frame)

    prediction = int(model.predict(scaled_features)[0])
    anomaly_score = float(model.decision_function(scaled_features)[0])

    if prediction == 1:
        result = "Genuine"
    else:
        result = "Suspicious"

    return {
        "result": result,
        "anomaly_score": anomaly_score,
    }


def train_model() -> None:
    """Train an IsolationForest on the engineered transaction features.

    Contamination is set to 0.05 as a cautious starting point. The dataset is
    built from real transaction records, so we expect only a small minority of
    rows to look unusual rather than assuming a large fraud rate.
    """
    raw_df = load_clean_data()
    feature_frame = prepare_feature_frame(raw_df)

    scaler = StandardScaler()
    scaled_features = scaler.fit_transform(feature_frame)

    model = IsolationForest(
        n_estimators=200,
        contamination=0.05,
        random_state=42,
    )
    model.fit(scaled_features)

    save_artifacts(model, scaler)

    predictions = model.predict(scaled_features)
    anomaly_scores = model.decision_function(scaled_features)
    anomaly_mask = predictions == -1
    anomaly_count = int(anomaly_mask.sum())
    total_count = int(len(raw_df))

    print("\n=== MODEL B TRAINING SUMMARY ===")
    print(f"Total transactions: {total_count}")
    print(f"Flagged as anomalies: {anomaly_count}")
    print(f"Anomaly rate: {anomaly_count / total_count:.2%}")
    print("Contamination setting: 0.05 (small cautious baseline for genuine data)")

    if anomaly_count == 0:
        print("\nNo anomalies were flagged on the training data.")
    else:
        # Show the most unusual transactions with their original raw fields so
        # the user can manually check whether the flags make sense.
        flagged = raw_df.loc[anomaly_mask].copy()
        flagged["anomaly_score"] = anomaly_scores[anomaly_mask]
        flagged = flagged.sort_values("anomaly_score")

        print("\nFive most anomalous transactions:")
        display_columns = [
            "REG_NO",
            "SENDER",
            "RECEIVER",
            "QUANTITY",
            "DATE_SENT",
            "QUANTITY_ZSCORE",
            "DAYS_SINCE_LAST_TRANSACTION",
            "QUANTITY_PER_DAY_RATIO",
            "anomaly_score",
        ]
        print(flagged[display_columns].head(5).to_string(index=False))

    print(f"\nSaved model to: {MODEL_PATH}")
    print(f"Saved scaler to: {SCALER_PATH}")
    print(f"Saved metadata to: {METADATA_PATH}")


if __name__ == "__main__":
    train_model()
