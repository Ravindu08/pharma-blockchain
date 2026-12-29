"""Prepare transaction data for Module B anomaly detection.

This script loads real transaction records, cleans the fields, derives
sender-based anomaly features, and saves a processed CSV for model training.
The feature logic is intentionally simple and explainable because it is meant
for a learning project rather than a production fraud system.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd


# Project-relative paths keep the script easy to run from the repository root.
BASE_DIR = Path(__file__).resolve().parents[1]
RAW_PATH = BASE_DIR / "data" / "transactions_raw.csv"
RAW_FALLBACK_PATH = BASE_DIR / "data" / "transactions_raw_5000.csv"
CLEAN_PATH = BASE_DIR / "data" / "transactions_clean.csv"


REQUIRED_COLUMNS = ["REG_NO", "SENDER", "RECEIVER", "QUANTITY", "DATE_SENT"]
OPTIONAL_COLUMNS = ["DAYS_SINCE_PRODUCTION"]
TEXT_COLUMNS = ["REG_NO", "SENDER", "RECEIVER", "PRODUCT_NAME", "MANUFACTURER", "DISTRIBUTOR", "CITY", "CHANNEL", "STATUS"]


def normalize_column_name(name: str) -> str:
    """Standardize a raw header so the script can use stable column names."""
    return " ".join(str(name).strip().upper().rstrip(".").split())


def clean_text_value(value: Any) -> str:
    """Trim whitespace, collapse repeated spaces, and standardize casing."""
    if value is None:
        return ""
    text = str(value).strip().upper()
    return " ".join(text.split())


def load_transaction_data() -> pd.DataFrame:
    """Load the raw transaction CSV using a few common Windows encodings."""
    if RAW_PATH.exists():
        source_path = RAW_PATH
    elif RAW_FALLBACK_PATH.exists():
        source_path = RAW_FALLBACK_PATH
    else:
        raise FileNotFoundError(
            f"Raw transaction dataset not found: {RAW_PATH} or {RAW_FALLBACK_PATH}"
        )

    for encoding in ("utf-8-sig", "cp1252", "latin1"):
        try:
            return pd.read_csv(source_path, dtype=str, encoding=encoding)
        except UnicodeDecodeError:
            continue

    raise UnicodeDecodeError(
        "csv-encoding",
        b"",
        0,
        1,
        f"Unable to decode {source_path} using utf-8-sig, cp1252, or latin1.",
    )


def clean_transaction_data(df: pd.DataFrame) -> pd.DataFrame:
    """Clean the raw data and build the fields used for anomaly detection."""
    cleaned = df.copy()
    cleaned.columns = [normalize_column_name(column) for column in cleaned.columns]
    cleaned = cleaned.fillna("")

    # Keep extra descriptive columns if they exist, but normalize any text-like
    # fields so later grouping and comparisons are consistent.
    for column in cleaned.columns:
        if column in TEXT_COLUMNS:
            cleaned[column] = cleaned[column].map(clean_text_value)

    # Quantity should be numeric because the anomaly features depend on it.
    cleaned["QUANTITY"] = pd.to_numeric(cleaned["QUANTITY"], errors="coerce")
    quantity_median = cleaned["QUANTITY"].median()
    cleaned["QUANTITY"] = cleaned["QUANTITY"].fillna(quantity_median).astype(float)

    # Parse the transaction date so we can measure time gaps between shipments.
    cleaned["DATE_SENT"] = pd.to_datetime(cleaned["DATE_SENT"], errors="coerce")
    cleaned = cleaned.dropna(subset=["DATE_SENT"])

    # If a days-since-production value is present, use it; otherwise build a
    # simple proxy from the available dates in the dataset.
    if "DAYS_SINCE_PRODUCTION" in cleaned.columns:
        cleaned["DAYS_SINCE_PRODUCTION"] = pd.to_numeric(
            cleaned["DAYS_SINCE_PRODUCTION"], errors="coerce"
        )
        cleaned["DAYS_SINCE_PRODUCTION"] = cleaned["DAYS_SINCE_PRODUCTION"].fillna(0.0)
    else:
        first_observed_date = cleaned["DATE_SENT"].min()
        cleaned["DAYS_SINCE_PRODUCTION"] = (
            cleaned["DATE_SENT"] - first_observed_date
        ).dt.days.clip(lower=0).astype(float)

    # Missing identifiers make the row less useful for sender-based modelling.
    for column in ["REG_NO", "SENDER", "RECEIVER"]:
        if column not in cleaned.columns:
            raise KeyError(f"Missing required column: {column}")
        cleaned = cleaned[cleaned[column] != ""].copy()

    cleaned = cleaned.sort_values(["SENDER", "DATE_SENT", "REG_NO"]).reset_index(drop=True)
    return cleaned


def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create the sender-based features that help flag suspicious shipments."""
    featured = df.copy()

    # Sender-country/receiver history is not always available, so the model uses
    # quantity patterns and time gaps as lightweight anomaly signals.
    sender_group = featured.groupby("SENDER")["QUANTITY"]
    sender_mean = sender_group.transform("mean")
    sender_std = sender_group.transform("std").fillna(0.0)

    featured["quantity_zscore"] = 0.0
    std_mask = sender_std > 0
    featured.loc[std_mask, "quantity_zscore"] = (
        (featured.loc[std_mask, "QUANTITY"] - sender_mean[std_mask])
        / sender_std[std_mask]
    )

    featured["days_since_last_transaction"] = (
        featured.groupby("SENDER")["DATE_SENT"].diff().dt.days.fillna(0).clip(lower=0)
    )

    # When the gap between shipments is very short, a large quantity is more
    # unusual, so we scale quantity by the time since the last transaction.
    featured["quantity_per_day_ratio"] = featured["QUANTITY"] / (
        featured["days_since_last_transaction"].clip(lower=1)
    )

    return featured


def save_clean_data(df: pd.DataFrame) -> None:
    """Write the cleaned and feature-engineered dataset to disk."""
    CLEAN_PATH.parent.mkdir(parents=True, exist_ok=True)
    output = df.copy()
    output["DATE_SENT"] = output["DATE_SENT"].dt.strftime("%Y-%m-%d")
    output.to_csv(CLEAN_PATH, index=False)
    print(f"Saved cleaned transaction dataset to: {CLEAN_PATH}")


def main() -> None:
    """Run the full cleaning and feature-engineering pipeline."""
    raw_df = load_transaction_data()
    print(f"Loaded raw transaction dataset with {len(raw_df)} rows and {len(raw_df.columns)} columns.")

    cleaned_df = clean_transaction_data(raw_df)
    featured_df = engineer_features(cleaned_df)

    print("\n=== TRANSACTION DATA EXPLORATION ===")
    print(f"Total cleaned rows: {len(featured_df)}")
    print("\nQuantity summary:")
    print(featured_df["QUANTITY"].describe())
    print("\nTop senders:")
    print(featured_df["SENDER"].value_counts().head(10))
    print("\nTop receivers:")
    print(featured_df["RECEIVER"].value_counts().head(10))

    save_clean_data(featured_df)


if __name__ == "__main__":
    main()
