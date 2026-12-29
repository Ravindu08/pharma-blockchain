"""Prepare 2026 NMRA registry and v3 pharmacy transactions with 5,000-row augmentation.

Run from repository root:
    .\\.venv\\Scripts\\python.exe pharma-blockchain-project\\ai\\scripts\\prepare_v3_datasets.py
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
import random
import re

import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"

NMRA_V2026_PATH = DATA_DIR / "MEDICINE_VALID_REGISTRATIONS_16.12.2026.xls"
NMRA_CLEAN_PATH = DATA_DIR / "nmra_clean.csv"

TX_V3_PATH = DATA_DIR / "Pharma_Supply_Chain_Transactions_Dataset_v3.xlsx"
TX_RAW_OUT_PATH = DATA_DIR / "transactions_raw.csv"

NON_MEDICINE_KEYWORDS = (
    "DIAPER",
    "WIPE",
    "SANITARY",
    "ENVELOPE",
    "PILL BOX",
    "SPACER",
    "LACTOGEN",
    "PEDIASURE",
    "ENFAGROW",
    "NAN ",
    "COW & GATE",
    "ANLENE",
    "DUREX",
    "PLASTER",
    "TOOTHPASTE",
    "SHAMPOO",
    "SOAP",
)

PHARMACIES = [
    ("PHARM_001", "Seeduwa", "Pharmacy"),
    ("PHARM_002", "Negombo", "Pharmacy"),
    ("PHARM_003", "Kandana", "Pharmacy"),
    ("PHARM_004", "Ragama", "Pharmacy"),
    ("PHARM_005", "Ja-Ela", "Pharmacy"),
]


def clean_text(value: object) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return " ".join(str(value).strip().upper().split())


def prepare_nmra_2026() -> pd.DataFrame:
    if not NMRA_V2026_PATH.exists():
        raise FileNotFoundError(f"Missing NMRA 2026 file: {NMRA_V2026_PATH}")

    df = pd.read_excel(NMRA_V2026_PATH, dtype=str).fillna("")
    df.columns = [" ".join(str(c).strip().upper().rstrip(".").split()) for c in df.columns]

    rename_map = {
        "BRAND NAME": "BRAND",
        "MANUFACTURER": "MANUFACTURE",
        "REG.TYPE": "VALIDATION",
        "GENERIC NAME": "GENERIC",
    }
    df = df.rename(columns=rename_map)

    for col in df.columns:
        df[col] = df[col].map(clean_text)

    df = df[df["REG.NO"] != ""].copy()
    df.to_csv(NMRA_CLEAN_PATH, index=False, encoding="utf-8-sig")
    print(f"[NMRA 2026] Saved {len(df)} clean rows -> {NMRA_CLEAN_PATH}")
    return df


def build_nmra_lookup(nmra_df: pd.DataFrame) -> dict[str, tuple[str, str]]:
    """Map leading brand/generic tokens to (REG.NO, MANUFACTURE)."""
    lookup: dict[str, tuple[str, str]] = {}
    for _, row in nmra_df.iterrows():
        reg_no = row.get("REG.NO", "")
        mfg = row.get("MANUFACTURE", "")
        brand = row.get("BRAND", "")
        if brand and brand != "***":
            lookup.setdefault(brand, (reg_no, mfg))
            first_word = brand.split()[0]
            if len(first_word) >= 4:
                lookup.setdefault(first_word, (reg_no, mfg))
        generic = row.get("GENERIC", "")
        if generic:
            first_word = generic.split()[0]
            if len(first_word) >= 5:
                lookup.setdefault(first_word, (reg_no, mfg))
    return lookup


def match_nmra(medicine_name: str, lookup: dict[str, tuple[str, str]]) -> tuple[str, str]:
    med = clean_text(medicine_name)
    if med in lookup:
        return lookup[med]
    tokens = re.findall(r"[A-Z0-9]+", med)
    for tok in tokens:
        if len(tok) >= 4 and tok in lookup:
            return lookup[tok]
    return ("M000000", "LOCAL_DISTRIBUTED_UNKNOWN")


def estimate_days_since_production(tx_date: pd.Timestamp, expiry_raw: str) -> int:
    expiry_str = clean_text(expiry_raw)
    if expiry_str and expiry_str != "NOT AVAILABLE":
        parsed = pd.to_datetime(expiry_str, errors="coerce")
        if pd.notna(parsed):
            days_to_expiry = (parsed - tx_date).days
            est = 730 - days_to_expiry
            return int(max(15, min(365, est)))
    return 60


def prepare_and_augment_transactions(nmra_df: pd.DataFrame, target_rows: int = 5000) -> pd.DataFrame:
    if not TX_V3_PATH.exists():
        raise FileNotFoundError(f"Missing Transactions v3 file: {TX_V3_PATH}")

    raw = pd.read_excel(TX_V3_PATH, sheet_name="Transactions", header=3)
    verified = raw[raw["Extraction_Status"] == "Verified"].copy()
    verified["Quantity"] = pd.to_numeric(verified["Quantity"], errors="coerce").fillna(0)
    verified = verified[verified["Quantity"] > 0].copy()

    def is_medicine(name: object) -> bool:
        text = clean_text(name)
        return not any(kw in text for kw in NON_MEDICINE_KEYWORDS)

    verified = verified[verified["Medicine_Name"].map(is_medicine)].copy()
    verified["Transaction_Date"] = pd.to_datetime(verified["Transaction_Date"], errors="coerce")
    verified = verified.dropna(subset=["Transaction_Date"]).copy()

    lookup = build_nmra_lookup(nmra_df)
    templates = []
    matched_count = 0
    for _, row in verified.iterrows():
        med_name = clean_text(row["Medicine_Name"])
        supplier = clean_text(row["Supplier_Name"])
        reg_no, mfg = match_nmra(med_name, lookup)
        if reg_no != "M000000":
            matched_count += 1
        days_prod = estimate_days_since_production(row["Transaction_Date"], row.get("Expiry_Date", ""))
        templates.append(
            {
                "reg_no": reg_no,
                "sender": supplier,
                "product_name": med_name,
                "manufacturer": mfg,
                "base_qty": float(row["Quantity"]),
                "days_since_production": days_prod,
            }
        )

    print(
        f"[Transactions v3] Cleaned verified medicine rows: {len(templates)} "
        f"(NMRA matched: {matched_count}/{len(templates)})"
    )

    rng = random.Random(42)
    start_date = datetime(2026, 7, 1)
    rows = []

    # Group templates by supplier so each supplier maintains realistic cadence & quantities.
    for i in range(target_rows):
        tpl = templates[i % len(templates)]
        pharmacy_id, city, channel = PHARMACIES[i % len(PHARMACIES)]

        # Jitter quantity around real observed quantity (+/- 25%, minimum 1)
        jitter = rng.uniform(0.75, 1.25)
        qty = max(1, int(round(tpl["base_qty"] * jitter)))

        # Spread transactions across ~180 days (6 months)
        day_offset = int((i / target_rows) * 180) + rng.randint(0, 2)
        tx_date = (start_date + timedelta(days=day_offset)).strftime("%Y-%m-%d")

        days_prod = max(7, min(365, tpl["days_since_production"] + rng.randint(-10, 15)))

        rows.append(
            {
                "REG_NO": tpl["reg_no"],
                "SENDER": tpl["sender"],
                "RECEIVER": pharmacy_id,
                "QUANTITY": qty,
                "DATE_SENT": tx_date,
                "DAYS_SINCE_PRODUCTION": days_prod,
                "PRODUCT_NAME": tpl["product_name"],
                "MANUFACTURER": tpl["manufacturer"],
                "DISTRIBUTOR": tpl["sender"],
                "CITY": city,
                "CHANNEL": channel,
                "STATUS": "VERIFIED",
            }
        )

    out_df = pd.DataFrame(rows)
    out_df.to_csv(TX_RAW_OUT_PATH, index=False, encoding="utf-8-sig")
    print(f"[Augmentation] Saved {len(out_df)} augmented rows -> {TX_RAW_OUT_PATH}")
    return out_df


def main() -> None:
    nmra_df = prepare_nmra_2026()
    prepare_and_augment_transactions(nmra_df, target_rows=5000)


if __name__ == "__main__":
    main()
