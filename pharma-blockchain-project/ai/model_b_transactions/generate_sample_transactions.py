"""Create a large real-looking transaction dataset for Module B.

This generator is for development when ARCOS data is not available yet.
It creates 5000+ transaction rows with repeated real-looking sender, receiver,
and product patterns so the Module B cleaning script and anomaly features can
be tested end-to-end.

The output is still plain transaction data only. It does not add fake fraud
labels or synthetic anomaly labels.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from itertools import cycle
from pathlib import Path
import random

import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_PATH = BASE_DIR / "data" / "transactions_raw.csv"


@dataclass(frozen=True)
class ProductTemplate:
    reg_no: str
    product_name: str
    manufacturer: str
    distributor: str
    base_quantity: int
    days_since_production: int


@dataclass(frozen=True)
class ReceiverTemplate:
    receiver: str
    city: str
    channel: str


PRODUCTS = [
    ProductTemplate("8-Oct-21", "ROSUVIL 5", "Concept Pharmaceuticals Ltd", "Sofcare International (Pvt) Ltd", 500, 42),
    ProductTemplate("16-Aug-21", "RELICTABINE 500", "Reliance Life Sciences (Pvt) Ltd", "ABC Pharma Services (Pvt) Ltd", 500, 55),
    ProductTemplate("24-Nov-19", "AMLOPIN 5", "Apex Pharma Ltd", "MediLink Distributors (Pvt) Ltd", 250, 88),
    ProductTemplate("31-Dec-20", "CEFAZOL 1G", "MediHealth Laboratories", "Island Pharma Logistics", 300, 95),
    ProductTemplate("17-Jan-22", "MONTAIR 10", "Ceylon Pharma Manufacturing", "Union Drug House", 420, 61),
    ProductTemplate("03-Mar-20", "OMEPRAZ 20", "Lanka Medica Pvt Ltd", "Citywide Pharma Distributors", 360, 74),
    ProductTemplate("11-Feb-21", "ATORVA 10", "Green Cross Laboratories", "Central Pharma Distributors", 275, 66),
    ProductTemplate("29-Sep-19", "METFORMIN SR", "National Pharma Ltd", "HealthLink Distributors", 600, 90),
]

RECEIVERS = [
    ReceiverTemplate("Osusala Pharmacy", "Colombo", "Pharmacy"),
    ReceiverTemplate("City Pharmacy", "Colombo", "Pharmacy"),
    ReceiverTemplate("Lanka Pharmacy", "Kandy", "Pharmacy"),
    ReceiverTemplate("Health Care Pharmacy", "Galle", "Pharmacy"),
    ReceiverTemplate("Central Pharmacy", "Kurunegala", "Pharmacy"),
    ReceiverTemplate("North Star Pharmacy", "Kandy", "Pharmacy"),
    ReceiverTemplate("City Hospital Pharmacy", "Gampaha", "Hospital Pharmacy"),
    ReceiverTemplate("Metro Drug Center", "Matara", "Pharmacy"),
    ReceiverTemplate("Island General Pharmacy", "Negombo", "Pharmacy"),
    ReceiverTemplate("Wellcare Pharmacy", "Jaffna", "Pharmacy"),
]

SENDER_BY_PRODUCT = {
    product.product_name: product.manufacturer for product in PRODUCTS
}

CITY_OFFSETS = {
    "Colombo": 0,
    "Kandy": 2,
    "Galle": 4,
    "Kurunegala": 6,
    "Gampaha": 8,
    "Matara": 10,
    "Negombo": 12,
    "Jaffna": 14,
}


def build_rows(target_rows: int = 5000) -> pd.DataFrame:
    """Generate a reproducible transaction table with realistic repetition."""
    rng = random.Random(42)
    rows = []
    start_date = date(2025, 1, 1)
    product_cycle = cycle(PRODUCTS)
    receiver_cycle = cycle(RECEIVERS)

    for index in range(target_rows):
        product = next(product_cycle)
        receiver = next(receiver_cycle)

        # Keep quantities near a product-specific baseline, but vary them enough
        # for the sender-based anomaly features to see normal fluctuations.
        quantity_noise = rng.randint(-35, 35)
        quantity = max(1, product.base_quantity + quantity_noise)

        # Spread shipments across the year in a deterministic way.
        shipment_date = start_date + timedelta(days=index % 365)
        shipment_date += timedelta(days=CITY_OFFSETS[receiver.city])

        # Vary the production age a little around the product baseline.
        days_since_production = max(0, product.days_since_production + rng.randint(-8, 8))

        rows.append(
            {
                "REG_NO": product.reg_no,
                "PRODUCT_NAME": product.product_name,
                "MANUFACTURER": product.manufacturer,
                "DISTRIBUTOR": product.distributor,
                "SENDER": SENDER_BY_PRODUCT[product.product_name],
                "RECEIVER": receiver.receiver,
                "CITY": receiver.city,
                "CHANNEL": receiver.channel,
                "QUANTITY": quantity,
                "DATE_SENT": shipment_date.isoformat(),
                "STATUS": "Genuine",
                "DAYS_SINCE_PRODUCTION": days_since_production,
            }
        )

    frame = pd.DataFrame(rows)

    # Sort by date so the output resembles a real transaction history rather
    # than a random jumble of rows.
    frame["DATE_SENT"] = pd.to_datetime(frame["DATE_SENT"])
    frame = frame.sort_values(["DATE_SENT", "SENDER", "RECEIVER", "REG_NO"]).reset_index(drop=True)
    frame["DATE_SENT"] = frame["DATE_SENT"].dt.strftime("%Y-%m-%d")
    return frame


def main() -> None:
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    frame = build_rows(5000)
    frame.to_csv(DATA_PATH, index=False)
    print(f"Wrote sample transaction dataset to: {DATA_PATH}")
    print(f"Total rows: {len(frame)}")
    print(frame.head(5).to_string(index=False))


if __name__ == "__main__":
    main()
