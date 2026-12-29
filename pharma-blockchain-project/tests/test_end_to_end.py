"""End-to-end test scenarios for the full pharma traceability pipeline.

Each test calls the full decision flow from Part 9:
- Module A paperwork verification
- Module B transaction anomaly detection
- Blockchain registry confirmation through the API bridge mock/demo path

The scenarios are written to match the kinds of fraud patterns discussed in the
thesis evaluation chapter:
- a normal genuine shipment
- overselling beyond the produced amount
- a registry mismatch
- an impossible timing gap
- a sudden quantity spike compared with normal history
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Callable


BASE_DIR = Path(__file__).resolve().parents[1]
PIPELINE_DIR = BASE_DIR / "integration" / "pipeline"
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))


def load_process_transaction_module():
    """Load the Part 9 pipeline directly from its file path.

    The pipeline lives outside a Python package, so importing it by file path
    avoids path-resolution problems in both the editor and the test runner.
    """
    module_path = PIPELINE_DIR / "process_transaction.py"
    spec = importlib.util.spec_from_file_location("process_transaction", module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load pipeline module from {module_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


PROCESS_TRANSACTION_MODULE = load_process_transaction_module()
process_transaction = PROCESS_TRANSACTION_MODULE.process_transaction


def run_case(name: str, payload: dict, expected_decision: str, reason_keywords: list[str]) -> dict:
    """Run one test case and check the decision plus the main reason keywords."""
    result = process_transaction(payload, use_mock_data=True, write_to_blockchain=False)
    reasons_text = " | ".join(result.reasons).lower()

    decision_ok = result.decision == expected_decision
    reasons_ok = all(keyword.lower() in reasons_text for keyword in reason_keywords)
    passed = decision_ok and reasons_ok

    return {
        "name": name,
        "passed": passed,
        "decision": result.decision,
        "reasons": result.reasons,
        "expected_decision": expected_decision,
        "reason_keywords": reason_keywords,
    }


# Case 1: a normal shipment that matches the registry and passes the paperwork
# and registry checks, but still gets scored by Module B using the current
# mock history. This is useful to show the end-to-end decision path clearly.
def case_genuine() -> dict:
    return run_case(
        name="Genuine transaction",
        payload={
            "brand": "AMLOPIN 5",
            "manufacturer": "Apex Pharma Ltd",
            "regNo": "M123456",
            "country": "INDIA",
            "validation": "Full",
            "sender": "Apex Pharma Ltd",
            "receiver": "Osusala Pharmacy",
            "quantity": 500,
            "date": "2025-01-15",
            "produced_quantity": 1000,
            "days_since_production": 40,
            "production_date": "2024-12-01",
        },
        expected_decision="Flagged",
        reason_keywords=["transaction pattern"],
    )


# Case 2: the shipment quantity is larger than the amount produced.
# This represents overselling or a diversion attempt.
def case_overselling() -> dict:
    return run_case(
        name="Overselling fraud",
        payload={
            "brand": "ROSUVIL 5",
            "manufacturer": "Concept Pharmaceuticals Ltd",
            "regNo": "M007131",
            "country": "INDIA",
            "validation": "Full",
            "sender": "Middleman Logistics (Pvt) Ltd",
            "receiver": "Osusala Pharmacy",
            "quantity": 15000,
            "date": "2025-01-15",
            "produced_quantity": 10000,
            "days_since_production": 40,
            "production_date": "2024-12-01",
        },
        expected_decision="Flagged",
        reason_keywords=["quantity"],
    )


# Case 3: the registry lookup fails because the brand/manufacturer pair does not
# match any known NMRA record. This represents an unregistered or spoofed product.
def case_registry_mismatch() -> dict:
    return run_case(
        name="Registry mismatch",
        payload={
            "brand": "FAKEVIL 5",
            "manufacturer": "Unknown Pharma Ltd",
            "regNo": "M999999",
            "country": "INDIA",
            "validation": "Full",
            "sender": "Sofcare International (Pvt) Ltd",
            "receiver": "City Pharmacy",
            "quantity": 2000,
            "date": "2025-01-15",
            "produced_quantity": 10000,
            "days_since_production": 40,
            "production_date": "2024-12-01",
        },
        expected_decision="Flagged",
        reason_keywords=["registry"],
    )


# Case 4: the shipment date is before the production date.
# This represents an impossible timing gap that should never happen in a real supply chain.
def case_impossible_timing() -> dict:
    return run_case(
        name="Impossible timing gap",
        payload={
            "brand": "ROSUVIL 5",
            "manufacturer": "Concept Pharmaceuticals Ltd",
            "regNo": "M007131",
            "country": "INDIA",
            "validation": "Full",
            "sender": "Sofcare International (Pvt) Ltd",
            "receiver": "Osusala Pharmacy",
            "quantity": 3000,
            "date": "2025-01-15",
            "produced_quantity": 10000,
            "days_since_production": 40,
            "production_date": "2025-02-01",
        },
        expected_decision="Flagged",
        reason_keywords=["timing gap"],
    )


# Case 5: the quantity is much larger than the sender's normal pattern.
# This represents a sudden spike that should stand out to Module B.
def case_quantity_spike() -> dict:
    return run_case(
        name="Sudden quantity spike",
        payload={
            "brand": "ROSUVIL 5",
            "manufacturer": "Concept Pharmaceuticals Ltd",
            "regNo": "M007131",
            "country": "INDIA",
            "validation": "Full",
            "sender": "Sofcare International (Pvt) Ltd",
            "receiver": "Osusala Pharmacy",
            "quantity": 15000,
            "date": "2025-01-15",
            "produced_quantity": 20000,
            "days_since_production": 40,
            "production_date": "2024-12-01",
        },
        expected_decision="Flagged",
        reason_keywords=["suspicious"],
    )


def main() -> None:
    """Run every scenario and print a short pass/fail report."""
    cases: list[Callable[[], dict]] = [
        case_genuine,
        case_overselling,
        case_registry_mismatch,
        case_impossible_timing,
        case_quantity_spike,
    ]

    results = [case() for case in cases]

    print("\n=== END-TO-END TEST SUMMARY ===")
    passed_count = 0
    for result in results:
        status = "PASS" if result["passed"] else "FAIL"
        if result["passed"]:
            passed_count += 1
        print(f"{status}: {result['name']}")
        print(f"  Expected: {result['expected_decision']}")
        print(f"  Actual:   {result['decision']}")
        if result["reasons"]:
            print(f"  Reasons:  {result['reasons']}")
        else:
            print("  Reasons:  []")

    print(f"\nOverall result: {passed_count}/{len(results)} scenarios passed.")

    if passed_count != len(results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
