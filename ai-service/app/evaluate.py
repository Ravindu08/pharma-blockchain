"""Model evaluation helper for Precision, Recall, F1-score, and False Positive Rate.

Only runs against explicitly provided labeled evaluation data or clearly marked
synthetic development test scenarios (never presented as real-world fraud results).
"""

from __future__ import annotations

import numpy as np
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score

from app.model import DualAnomalyDetector


def evaluate_predictions(y_true: list[int], y_pred: list[int]) -> dict[str, float]:
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    fpr = fp / max(fp + tn, 1)
    return {
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "false_positive_rate": round(float(fpr), 4),
    }


if __name__ == "__main__":
    det = DualAnomalyDetector(threshold=0.60)
    det.fit()

    # Clearly labeled synthetic development test set (Normal=0, Synthetic Anomaly=1)
    rng = np.random.default_rng(99)
    y_true, y_pred = [], []

    for _ in range(30):
        qty = float(rng.integers(2, 20))
        price = float(rng.uniform(400, 1800))
        res = det.score_one(
            {
                "quantity": qty,
                "unit_price": price,
                "total_price": qty * price,
                "transaction_frequency": 4,
                "medicine_type_code": 5,
                "sender_tx_count": 30,
                "receiver_tx_count": 20,
                "days_to_expiry": 450,
                "hours_since_last_tx": 72,
            }
        )
        y_true.append(0)
        y_pred.append(1 if res["is_suspicious"] else 0)

    for _ in range(15):
        qty = float(rng.integers(5000, 20000))
        price = float(rng.uniform(5000, 15000))
        res = det.score_one(
            {
                "quantity": qty,
                "unit_price": price,
                "total_price": qty * price,
                "transaction_frequency": 60,
                "medicine_type_code": 5,
                "sender_tx_count": 2,
                "receiver_tx_count": 1,
                "days_to_expiry": 10,
                "hours_since_last_tx": 0.1,
            }
        )
        y_true.append(1)
        y_pred.append(1 if res["is_suspicious"] else 0)

    print("Synthetic Development Evaluation:", evaluate_predictions(y_true, y_pred))
