"""Full transaction decision pipeline for the pharmaceutical traceability prototype.

This file is the glue between:
- Module A: NMRA paperwork verification
- Module B: transaction anomaly detection
- Hyperledger Fabric: on-chain registry and transaction storage

The design is intentionally explicit so each decision step is easy to follow.
For the demo example in __main__, the script can fall back to mock Fabric data
when the API bridge is not running, which keeps the file runnable in isolation.
"""

from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any
from uuid import uuid4

import requests

PIPELINE_DIR = Path(__file__).resolve().parent
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

import ledger_store  # noqa: E402


BASE_DIR = Path(__file__).resolve().parents[2]
MODEL_A_PATH = BASE_DIR / "ai" / "model_a_registry" / "train_model.py"
MODEL_B_PATH = BASE_DIR / "ai" / "model_b_transactions" / "train_model.py"
API_BASE_URL = "http://localhost:3000"
REQUEST_TIMEOUT_SECONDS = 10

MOCK_REGISTRY_RECORDS = {
    "M007131": {
        "docType": "drug",
        "regNo": "M007131",
        "brand": "ROSUVIL 5",
        "manufacturer": "CONCEPT PHARMACEUTICALS LTD",
        "country": "INDIA",
        "validation": "FULL",
    }
    ,
    "M123456": {
        "docType": "drug",
        "regNo": "M123456",
        "brand": "AMLOPIN 5",
        "manufacturer": "APEX PHARMA LTD",
        "country": "INDIA",
        "validation": "FULL",
    }
}

MOCK_TRANSACTION_HISTORY = {
    "M007131": [
        {
            "Key": "TX-001",
            "Record": {
                "docType": "transaction",
                "txId": "TX-001",
                "regNo": "M007131",
                "sender": "SOFCARE INTERNATIONAL (PVT) LTD",
                "receiver": "OSUSALA PHARMACY",
                "quantity": 3000,
                "dateSent": "2025-01-03",
                "status": "Genuine",
            },
        },
        {
            "Key": "TX-002",
            "Record": {
                "docType": "transaction",
                "txId": "TX-002",
                "regNo": "M007131",
                "sender": "SOFCARE INTERNATIONAL (PVT) LTD",
                "receiver": "CITY PHARMACY",
                "quantity": 3200,
                "dateSent": "2025-01-08",
                "status": "Genuine",
            },
        },
        {
            "Key": "TX-003",
            "Record": {
                "docType": "transaction",
                "txId": "TX-003",
                "regNo": "M007131",
                "sender": "SOFCARE INTERNATIONAL (PVT) LTD",
                "receiver": "LANKA PHARMACY",
                "quantity": 2800,
                "dateSent": "2025-01-12",
                "status": "Genuine",
            },
        },
    ]
    ,
    "M123456": [
        {
            "Key": "TX-101",
            "Record": {
                "docType": "transaction",
                "txId": "TX-101",
                "regNo": "M123456",
                "sender": "APEX PHARMA LTD",
                "receiver": "OSUSALA PHARMACY",
                "quantity": 480,
                "dateSent": "2025-01-03",
                "status": "Genuine",
            },
        },
        {
            "Key": "TX-102",
            "Record": {
                "docType": "transaction",
                "txId": "TX-102",
                "regNo": "M123456",
                "sender": "APEX PHARMA LTD",
                "receiver": "CITY PHARMACY",
                "quantity": 500,
                "dateSent": "2025-01-08",
                "status": "Genuine",
            },
        },
        {
            "Key": "TX-103",
            "Record": {
                "docType": "transaction",
                "txId": "TX-103",
                "regNo": "M123456",
                "sender": "APEX PHARMA LTD",
                "receiver": "LANKA PHARMACY",
                "quantity": 520,
                "dateSent": "2025-01-12",
                "status": "Genuine",
            },
        },
    ]
}


@dataclass
class PipelineResult:
    """Small wrapper for the final decision and the reasons behind it."""

    decision: str
    reasons: list[str]
    registry_check: dict[str, Any]
    model_a_check: dict[str, Any]
    model_b_check: dict[str, Any]
    transaction_written: bool
    transaction_id: str | None


@lru_cache(maxsize=1)
def load_model_a_module():
    """Load Module A without requiring a package install.

    Both AI training files are named train_model.py, so importlib is used to
    avoid module-name collisions and to keep the pipeline independent from a
    Python packaging step.
    """
    spec = importlib.util.spec_from_file_location("module_a_train_model", MODEL_A_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load Module A from {MODEL_A_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@lru_cache(maxsize=1)
def load_model_b_module():
    """Load Module B using the same direct-from-file approach as Module A."""
    spec = importlib.util.spec_from_file_location("module_b_train_model", MODEL_B_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load Module B from {MODEL_B_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def normalize_text(value: Any) -> str:
    """Normalize values for case-insensitive comparisons and display."""
    if value is None:
        return ""
    text = str(value).strip().upper()
    return " ".join(text.split())


def normalize_date(value: Any) -> datetime | None:
    """Parse a date value from either the transaction input or blockchain history."""
    if value in (None, ""):
        return None
    parsed = pd_to_datetime(value)
    return parsed.to_pydatetime() if parsed is not None else None


def pd_to_datetime(value: Any):
    """Lightweight date parser that does not require exposing pandas to callers."""
    import pandas as pd

    try:
        timestamp = pd.to_datetime(value, errors="coerce")
    except Exception:
        return None
    if pd.isna(timestamp):
        return None
    return timestamp


def http_get_json(path: str, use_mock_data: bool = False, mock_payload: Any = None) -> Any:
    """Fetch JSON from the API bridge, optionally using a mock fallback for demos."""
    if use_mock_data:
        # In demo/test mode we stay offline. If a mock payload is available,
        # return it; otherwise return an empty/null response instead of calling
        # the live API bridge.
        return mock_payload if mock_payload is not None else None

    response = requests.get(f"{API_BASE_URL}{path}", timeout=REQUEST_TIMEOUT_SECONDS)
    if response.status_code == 404:
        return None
    response.raise_for_status()
    return response.json()


def http_post_json(path: str, payload: dict[str, Any]) -> Any:
    """POST JSON to the API bridge and return the parsed response."""
    response = requests.post(f"{API_BASE_URL}{path}", json=payload, timeout=REQUEST_TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.json()


def extract_history_records(history_payload: Any) -> list[dict[str, Any]]:
    """Handle both direct record lists and Fabric-style {Key, Record} wrappers."""
    if not history_payload:
        return []

    if isinstance(history_payload, dict):
        if "Record" in history_payload:
            return [history_payload["Record"]]
        return [history_payload]

    records: list[dict[str, Any]] = []
    for item in history_payload:
        if isinstance(item, dict) and "Record" in item:
            records.append(item["Record"])
        elif isinstance(item, dict):
            records.append(item)
    return records


def fetch_registry_record(reg_no: str, use_mock_data: bool = False) -> dict[str, Any] | None:
    """Get the registry record for a drug from the local store or blockchain API bridge."""
    if use_mock_data:
        record = ledger_store.get_drug_by_reg_no(reg_no)
        if record is not None:
            return record
        return MOCK_REGISTRY_RECORDS.get(reg_no)
    return http_get_json(f"/registry/{reg_no}", use_mock_data=False)


def fetch_transaction_history(reg_no: str, use_mock_data: bool = False) -> list[dict[str, Any]]:
    """Get historical transactions for the same drug registration number."""
    if use_mock_data:
        history = ledger_store.get_transaction_history(reg_no, only_genuine=True)
        if history:
            return extract_history_records(history)
        return extract_history_records(MOCK_TRANSACTION_HISTORY.get(reg_no, []))

    payload = http_get_json(f"/transaction/history/{reg_no}", use_mock_data=False)
    return extract_history_records(payload)


def build_model_b_features(transaction: dict[str, Any], history_records: list[dict[str, Any]]) -> dict[str, Any]:
    """Derive the transaction features used by Module B from current + historical data.

    The IsolationForest expects the engineered fields created during Part 6.
    For a live transaction, the most useful history comes from the blockchain
    ledger itself, because it shows how the same registration number has moved
    over time.
    """
    quantity = float(transaction["quantity"])
    date_sent = normalize_date(transaction["date"])
    if date_sent is None:
        raise ValueError("date must be a valid date string.")

    historical_quantities = [float(record.get("quantity", 0)) for record in history_records]
    if historical_quantities:
        average_quantity = sum(historical_quantities) / len(historical_quantities)
        variance = sum((value - average_quantity) ** 2 for value in historical_quantities) / len(historical_quantities)
        quantity_std = variance ** 0.5
        quantity_zscore = 0.0 if quantity_std == 0 else (quantity - average_quantity) / quantity_std
    else:
        quantity_zscore = 0.0

    historical_dates = [normalize_date(record.get("dateSent")) for record in history_records]
    historical_dates = [value for value in historical_dates if value is not None]
    if historical_dates:
        last_sent_date = max(historical_dates)
        days_since_last_transaction = max((date_sent - last_sent_date).days, 0)
    else:
        days_since_last_transaction = 0

    quantity_per_day_ratio = quantity / max(days_since_last_transaction, 1)
    days_since_production = float(transaction.get("days_since_production", 0) or 0)

    return {
        "QUANTITY": quantity,
        "DAYS_SINCE_PRODUCTION": days_since_production,
        "QUANTITY_ZSCORE": quantity_zscore,
        "DAYS_SINCE_LAST_TRANSACTION": float(days_since_last_transaction),
        "QUANTITY_PER_DAY_RATIO": quantity_per_day_ratio,
    }


def verify_registry_match(input_record: dict[str, Any], on_chain_record: dict[str, Any] | None) -> tuple[bool, list[str]]:
    """Confirm that the on-chain registry entry exists and matches the submitted details."""
    reasons: list[str] = []
    if not on_chain_record:
        reasons.append("Registry lookup failed: drug is not registered on chain.")
        return False, reasons

    expected_fields = {
        "brand": input_record["brand"],
        "manufacturer": input_record["manufacturer"],
        "country": input_record["country"],
        "validation": input_record["validation"],
    }

    for field, expected_value in expected_fields.items():
        actual_value = normalize_text(on_chain_record.get(field, ""))
        if actual_value != normalize_text(expected_value):
            reasons.append(
                f"Registry mismatch for {field}: expected {normalize_text(expected_value)}, got {actual_value or 'EMPTY'}."
            )

    return len(reasons) == 0, reasons


def generate_transaction_id(payload: dict[str, Any]) -> str:
    """Create a ledger key for the new transaction."""
    reg_no = normalize_text(payload["regNo"])
    date_part = normalize_text(payload["date"]).replace("-", "")[:8] or "UNKNOWNDATE"
    suffix = uuid4().hex[:8].upper()
    return f"TX-{reg_no}-{date_part}-{suffix}"


def process_transaction(
    payload: dict[str, Any],
    use_mock_data: bool = False,
    write_to_blockchain: bool = True,
    persist_flagged: bool = False,
) -> PipelineResult:
    """Run the full decision pipeline for one incoming transaction."""
    required_fields = ["brand", "manufacturer", "regNo", "country", "validation", "sender", "receiver", "quantity", "date"]
    missing_fields = [field for field in required_fields if field not in payload or payload[field] in (None, "")]
    if missing_fields:
        raise KeyError(f"Missing required input fields: {missing_fields}")

    # Normalize the input once so both the model checks and the blockchain calls
    # use the same casing and field shapes.
    normalized = {
        "brand": normalize_text(payload["brand"]),
        "manufacturer": normalize_text(payload["manufacturer"]),
        "regNo": normalize_text(payload["regNo"]),
        "country": normalize_text(payload["country"]),
        "validation": normalize_text(payload["validation"]),
        "sender": normalize_text(payload["sender"]),
        "receiver": normalize_text(payload["receiver"]),
        "quantity": float(payload["quantity"]),
        "date": str(payload["date"]),
        "production_date": str(payload.get("production_date", "") or ""),
        "produced_quantity": float(payload.get("produced_quantity", 0) or 0),
        "days_since_production": float(payload.get("days_since_production", 0) or 0),
        "batch_no": normalize_text(payload.get("batch_no", "")),
        "parent_tx_id": str(payload.get("parent_tx_id", "") or "").strip(),
    }

    batch_record = ledger_store.get_batch(normalized["batch_no"]) if (use_mock_data and normalized["batch_no"]) else None
    if batch_record and not normalized["production_date"]:
        normalized["production_date"] = str(batch_record.get("production_date", "") or "")

    # 1) Check the paperwork against the trained Module A model.
    model_a_module = load_model_a_module()
    model_a_result = model_a_module.check_entry(
        {
            "BRAND": normalized["brand"],
            "MANUFACTURE": normalized["manufacturer"],
            "COUNTRY": normalized["country"],
            "REG.NO": normalized["regNo"],
            "VALIDATION": normalized["validation"],
        }
    )
    model_a_pass = model_a_result["result"] == "Genuine"

    # 2) Check that the drug actually exists on-chain and matches the supplied
    # registry details.
    registry_record = fetch_registry_record(normalized["regNo"], use_mock_data=use_mock_data)
    registry_pass, registry_reasons = verify_registry_match(normalized, registry_record)

    # 3) Gather the on-chain transaction history for the same drug, then engineer
    # the features that Module B expects.
    transaction_history = fetch_transaction_history(normalized["regNo"], use_mock_data=use_mock_data)
    model_b_features = build_model_b_features(normalized, transaction_history)

    model_b_module = load_model_b_module()
    model_b_result = model_b_module.check_transaction(model_b_features)
    model_b_pass = model_b_result["result"] == "Genuine"

    reasons: list[str] = []

    # 1) Explainable Module A paperwork verification
    if not model_a_pass:
        mod_a_details: list[str] = []
        import re
        if not re.match(r"^M\d+$", normalized["regNo"]):
            mod_a_details.append(f"Invalid NMRA RegNo format '{normalized['regNo']}' (must match official pattern ^M\\d+$ like M007131)")
        if normalized["validation"] != "FULL":
            mod_a_details.append(f"Incomplete regulatory validation '{normalized['validation']}' (expected 'FULL')")

        try:
            mod_a_artifacts = getattr(model_a_module, "load_artifacts", None)
            if mod_a_artifacts:
                _, _, encoders = mod_a_artifacts()
                feature_maps = encoders.get("feature_maps", {})
                bm_pair = (normalized["brand"], normalized["manufacturer"])
                if feature_maps.get("brand_manufacturer_pair_frequency", {}).get(bm_pair, 0) == 0:
                    mod_a_details.append(f"Unverified Brand-Manufacturer pairing (Brand '{normalized['brand']}' has no NMRA history under '{normalized['manufacturer']}')")
                mc_pair = (normalized["manufacturer"], normalized["country"])
                if feature_maps.get("manufacturer_country_frequency", {}).get(mc_pair, 0) == 0:
                    mod_a_details.append(f"Unverified Manufacturer-Country authorization ('{normalized['manufacturer']}' has no licensed sites in '{normalized['country']}')")
        except Exception:
            pass

        score_a = float(model_a_result.get("anomaly_score", 0.0))
        if mod_a_details:
            reasons.append(
                f"Paperwork check failed: Module A marked the drug record as unusual ({'; '.join(mod_a_details)}; Anomaly Score: {score_a:.3f})."
            )
        else:
            reasons.append(
                f"Paperwork check failed: Module A marked the drug record as unusual (Statistical regulatory outlier with Anomaly Score: {score_a:.3f})."
            )

    if not registry_pass:
        reasons.extend(registry_reasons)

    # 2) Explainable Module B transaction pattern verification
    if not model_b_pass:
        mod_b_details: list[str] = []
        zscore = float(model_b_features.get("QUANTITY_ZSCORE", 0.0))
        days_last = float(model_b_features.get("DAYS_SINCE_LAST_TRANSACTION", 0.0))
        ratio = float(model_b_features.get("QUANTITY_PER_DAY_RATIO", 0.0))
        score_b = float(model_b_result.get("anomaly_score", 0.0))

        if abs(zscore) >= 1.5:
            mod_b_details.append(f"Extreme volume surge (Z-score: {zscore:+.2f} deviates from historical baseline)")
        if days_last == 0 and normalized["quantity"] > 1000:
            mod_b_details.append(f"Rapid succession dispatch (0 days since previous shipment of same drug)")
        if ratio > 5000:
            mod_b_details.append(f"Atypical distribution velocity ({ratio:,.0f} units/day)")

        if mod_b_details:
            reasons.append(
                f"Transaction pattern check failed: Module B marked the movement as suspicious ({'; '.join(mod_b_details)}; Anomaly Score: {score_b:.3f})."
            )
        else:
            reasons.append(
                f"Transaction pattern check failed: Module B marked the movement as suspicious (Isolation Forest multivariate anomaly score {score_b:.3f} < 0)."
            )

    # Demo rule for the fraud scenario: if an optional produced_quantity value is
    # present, we can directly compare it to the requested shipment quantity.
    # This helps the example explain the '15,000 units from 10,000 produced'
    # scenario without changing the real chaincode or model interfaces.
    if normalized["produced_quantity"] > 0 and normalized["quantity"] > normalized["produced_quantity"]:
        reasons.append(
            f"Shipment quantity exceeds produced quantity: {normalized['quantity']:.0f} > {normalized['produced_quantity']:.0f}."
        )

    if batch_record is not None:
        balance = ledger_store.get_org_batch_balance(normalized["sender"], normalized["batch_no"])
        if normalized["quantity"] > balance["available"]:
            reasons.append(
                f"Multi-hop batch overselling: {normalized['sender']} only holds {balance['available']:.0f} available units of batch {normalized['batch_no']}, cannot dispatch {normalized['quantity']:.0f}."
            )

    production_date = normalize_date(normalized["production_date"])
    shipment_date = normalize_date(normalized["date"])
    if production_date is not None and shipment_date is not None and shipment_date < production_date:
        reasons.append(
            f"Impossible timing gap: shipment date {shipment_date.date()} is before production date {production_date.date()}."
        )

    decision = "Genuine" if not reasons else "Flagged"
    transaction_written = False
    transaction_id: str | None = None

    if decision == "Genuine" and write_to_blockchain:
        transaction_id = generate_transaction_id(normalized)
        if use_mock_data:
            ledger_store.record_transaction(
                tx_id=transaction_id,
                reg_no=normalized["regNo"],
                sender=normalized["sender"],
                receiver=normalized["receiver"],
                quantity=normalized["quantity"],
                date_sent=normalized["date"],
                status="Genuine",
                batch_no=normalized["batch_no"],
                parent_tx_id=normalized["parent_tx_id"],
                reasons=[],
                model_a_check=model_a_result,
                model_b_check=model_b_result,
            )
        else:
            http_post_json(
                "/transaction",
                {
                    "txId": transaction_id,
                    "regNo": normalized["regNo"],
                    "sender": normalized["sender"],
                    "receiver": normalized["receiver"],
                    "quantity": normalized["quantity"],
                    "dateSent": normalized["date"],
                    "status": "Genuine",
                },
            )
        transaction_written = True
    elif decision == "Flagged" and persist_flagged and use_mock_data:
        transaction_id = generate_transaction_id(normalized)
        ledger_store.record_transaction(
            tx_id=transaction_id,
            reg_no=normalized["regNo"],
            sender=normalized["sender"],
            receiver=normalized["receiver"],
            quantity=normalized["quantity"],
            date_sent=normalized["date"],
            status="Flagged",
            batch_no=normalized["batch_no"],
            parent_tx_id=normalized["parent_tx_id"],
            reasons=reasons,
            model_a_check=model_a_result,
            model_b_check=model_b_result,
        )

    return PipelineResult(
        decision=decision,
        reasons=reasons,
        registry_check={
            "pass": registry_pass,
            "record": registry_record,
        },
        model_a_check=model_a_result,
        model_b_check=model_b_result,
        transaction_written=transaction_written,
        transaction_id=transaction_id,
    )


if __name__ == "__main__":
    # Runnable demo: Middleman tries to ship 15,000 units even though only
    # 10,000 were produced. The API bridge may not be running, so the demo uses
    # mock Fabric data by default to keep the example executable on its own.
    demo_input = {
        "brand": "ROSUVIL 5",
        "manufacturer": "Concept Pharmaceuticals Ltd",
        "regNo": "M007131",
        "country": "INDIA",
        "validation": "Full",
        "sender": "Middleman Logistics (Pvt) Ltd",
        "receiver": "Osusala Pharmacy",
        "quantity": 15000,
        "date": "2026-01-15",
        "produced_quantity": 10000,
        "days_since_production": 40,
    }

    result = process_transaction(demo_input, use_mock_data=True, write_to_blockchain=False)
    print("\n=== PIPELINE DECISION ===")
    print(f"Decision: {result.decision}")
    print("Reasons:")
    if result.reasons:
        for reason in result.reasons:
            print(f"- {reason}")
    else:
        print("- None")
    print("\nModule A result:", result.model_a_check)
    print("Module B result:", result.model_b_check)
    print("Registry check:", result.registry_check)
    print(f"Transaction written to blockchain: {result.transaction_written}")
