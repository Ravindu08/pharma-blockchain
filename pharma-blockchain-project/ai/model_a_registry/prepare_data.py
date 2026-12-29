"""Prepare the NMRA registry dataset for Module A.

This script loads the real NMRA CSV, cleans common text issues, prints a few
basic exploratory summaries, flags duplicate REG.NO values, and saves a cleaned
copy for later model training.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd


# Project-relative paths so the script is easy to run from the repository root.
BASE_DIR = Path(__file__).resolve().parents[1]
RAW_PATH = BASE_DIR / "data" / "nmra_raw.csv"
RAW_FALLBACK_PATH = BASE_DIR / "data" / "nmra_raw.csv.xls"
CLEAN_PATH = BASE_DIR / "data" / "nmra_clean.csv"


def clean_text_series(series: pd.Series) -> pd.Series:
    """Trim whitespace, collapse repeated spaces, and standardize casing."""
    return (
        series.astype("string")
        .fillna("")
        .str.strip()
        .str.replace(r"\s+", " ", regex=True)
        .str.upper()
    )


def normalize_column_name(name: str) -> str:
    """Standardize a raw header so the script can use stable column names."""
    return " ".join(str(name).strip().upper().rstrip(".").split())


def load_nmra_data() -> pd.DataFrame:
    """Load the raw NMRA dataset from the expected CSV file."""
    if RAW_PATH.exists():
        source_path = RAW_PATH
    elif RAW_FALLBACK_PATH.exists():
        source_path = RAW_FALLBACK_PATH
    else:
        raise FileNotFoundError(
            f"Raw NMRA dataset not found: {RAW_PATH} or {RAW_FALLBACK_PATH}"
        )

    # The source file may be a real Excel workbook saved with an .xls suffix,
    # so we choose the reader from the file extension instead of assuming CSV.
    if source_path.suffix.lower() in {".xls", ".xlsx"} or source_path.name.endswith(".csv.xls"):
        return pd.read_excel(source_path, dtype=str)

    # CSV exports from Excel are often saved with Windows encodings instead of
    # UTF-8, so we try a small set of common text encodings before failing.
    for encoding in ("utf-8-sig", "cp1252", "latin1"):
        try:
            return pd.read_csv(source_path, dtype=str, encoding=encoding)
        except UnicodeDecodeError:
            continue

    # If all of the common encodings fail, raise a clear error for the user.
    raise UnicodeDecodeError(
        "csv-encoding",
        b"",
        0,
        1,
        f"Unable to decode {source_path} using utf-8-sig, cp1252, or latin1."
    )


def clean_nmra_data(df: pd.DataFrame) -> pd.DataFrame:
    """Clean the dataset without adding any synthetic or fake examples."""
    cleaned = df.copy()

    # Normalize the header names first because the exported file uses slightly
    # different punctuation than the column names listed in the project brief.
    cleaned.columns = [normalize_column_name(column) for column in cleaned.columns]

    # Replace missing values with empty strings first so the text cleanup steps
    # can run consistently across all string-like columns.
    cleaned = cleaned.fillna("")

    # Normalize every text column so the registry lookup fields are consistent.
    for column in cleaned.columns:
        cleaned[column] = clean_text_series(cleaned[column])

    # REG.NO is the key field for Module A, so rows without it are not useful.
    cleaned = cleaned[cleaned["REG.NO"] != ""].copy()

    return cleaned


def explore_nmra_data(df: pd.DataFrame) -> None:
    """Print a small set of summaries to help understand the registry data."""
    print("\n=== NMRA DATA EXPLORATION ===")

    for column in ["MANUFACTURE", "COUNTRY", "VALIDATION"]:
        if column in df.columns:
            print(f"\nValue counts for {column}:")
            print(df[column].value_counts(dropna=False).head(20))

    if "REG.NO" in df.columns:
        duplicate_mask = df["REG.NO"].duplicated(keep=False)
        duplicate_rows = df.loc[duplicate_mask].sort_values("REG.NO")

        print("\nDuplicate REG.NO entries:")
        if duplicate_rows.empty:
            print("No duplicate REG.NO values found.")
        else:
            print(duplicate_rows[["BRAND", "MANUFACTURE", "REG.NO", "VALIDATION"]].to_string(index=False))


def save_clean_data(df: pd.DataFrame) -> None:
    """Write the cleaned dataset to disk for later use by the AI pipeline."""
    CLEAN_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(CLEAN_PATH, index=False)
    print(f"\nSaved cleaned NMRA dataset to: {CLEAN_PATH}")


def main() -> None:
    """Run the full NMRA preparation workflow."""
    raw_df = load_nmra_data()
    print(f"Loaded raw NMRA dataset with {len(raw_df)} rows and {len(raw_df.columns)} columns.")

    cleaned_df = clean_nmra_data(raw_df)
    print(f"Cleaned NMRA dataset now has {len(cleaned_df)} rows.")

    explore_nmra_data(cleaned_df)
    save_clean_data(cleaned_df)


if __name__ == "__main__":
    main()
