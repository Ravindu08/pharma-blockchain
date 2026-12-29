"""Dual Anomaly Detection Engine: Isolation Forest + Autoencoder Neural Network.

Detects unusual pharmaceutical supply chain transaction behavior.
Note: An anomaly score indicates unusual transaction patterns only and does NOT
prove that a medicine is counterfeit.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler

try:
    import tensorflow as tf  # type: ignore

    HAS_TENSORFLOW = True
except Exception:
    tf = None
    HAS_TENSORFLOW = False


FEATURE_COLUMNS = [
    "quantity",
    "unit_price",
    "total_price",
    "transaction_frequency",
    "medicine_type_code",
    "sender_tx_count",
    "receiver_tx_count",
    "days_to_expiry",
    "hours_since_last_tx",
]

ARTIFACT_DIR = Path(__file__).resolve().parent.parent / "artifacts"
ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)


def _build_keras_autoencoder(input_dim: int):
    inputs = tf.keras.Input(shape=(input_dim,))
    encoded = tf.keras.layers.Dense(6, activation="relu")(inputs)
    bottleneck = tf.keras.layers.Dense(3, activation="relu")(encoded)
    decoded = tf.keras.layers.Dense(6, activation="relu")(bottleneck)
    outputs = tf.keras.layers.Dense(input_dim, activation="linear")(decoded)
    model = tf.keras.Model(inputs, outputs)
    model.compile(optimizer="adam", loss="mse")
    return model


class DualAnomalyDetector:
    def __init__(self, threshold: float | None = None) -> None:
        self.threshold = float(threshold or os.getenv("ANOMALY_THRESHOLD", "0.65"))
        self.scaler = StandardScaler()
        self.iforest = IsolationForest(
            n_estimators=150,
            contamination=0.05,
            random_state=42,
        )
        self.autoencoder: Any = None
        self.autoencoder_backend = "tensorflow.keras" if HAS_TENSORFLOW else "sklearn.MLPRegressor"
        self.ae_error_scale = 1.0
        self.if_score_min = -0.25
        self.if_score_max = 0.25
        self.feature_means = np.zeros(len(FEATURE_COLUMNS))
        self.feature_stds = np.ones(len(FEATURE_COLUMNS))
        self.is_trained = False

    def _build_baseline_matrix(self) -> np.ndarray:
        """Build baseline training matrix from real/augmented dataset if present,
        otherwise use a clearly marked synthetic development baseline."""
        repo_csv = (
            Path(__file__).resolve().parents[2]
            / "ai-service"
            / "data"
            / "transactions_clean.csv"
        )
        rng = np.random.default_rng(42)
        if repo_csv.exists():
            df = pd.read_csv(repo_csv).head(1500)
            n = len(df)
            qty = pd.to_numeric(df.get("QUANTITY", 5), errors="coerce").fillna(5).to_numpy()
            unit_price = rng.uniform(250, 2500, size=n)
            total_price = qty * unit_price
            tx_freq = rng.integers(1, 15, size=n)
            med_type = np.array([abs(hash(str(x))) % 20 for x in df.get("REG_NO", ["M000000"] * n)])
            sender_cnt = rng.integers(1, 120, size=n)
            receiver_cnt = rng.integers(1, 60, size=n)
            days_exp = rng.integers(180, 900, size=n)
            if "DAYS_SINCE_LAST_TRANSACTION" in df.columns:
                hours_gap = pd.to_numeric(df["DAYS_SINCE_LAST_TRANSACTION"], errors="coerce").fillna(3).to_numpy() * 24.0
            else:
                hours_gap = rng.uniform(0.5, 168.0, size=n)
            return np.column_stack(
                [qty, unit_price, total_price, tx_freq, med_type, sender_cnt, receiver_cnt, days_exp, hours_gap]
            )

        # Synthetic development baseline (only when CSV is absent)
        n = 600
        qty = rng.lognormal(mean=2.5, sigma=0.7, size=n).clip(1, 200)
        unit_price = rng.uniform(200, 3000, size=n)
        total_price = qty * unit_price
        tx_freq = rng.integers(1, 12, size=n)
        med_type = rng.integers(0, 20, size=n)
        sender_cnt = rng.integers(5, 100, size=n)
        receiver_cnt = rng.integers(3, 50, size=n)
        days_exp = rng.integers(180, 900, size=n)
        hours_gap = rng.uniform(12, 240, size=n)
        return np.column_stack(
            [qty, unit_price, total_price, tx_freq, med_type, sender_cnt, receiver_cnt, days_exp, hours_gap]
        )

    def fit(self, X: np.ndarray | None = None) -> None:
        if X is None:
            X = self._build_baseline_matrix()

        X_scaled = self.scaler.fit_transform(X)
        self.feature_means = self.scaler.mean_
        self.feature_stds = np.where(self.scaler.scale_ == 0, 1.0, self.scaler.scale_)

        self.iforest.fit(X_scaled)
        if_raw = self.iforest.decision_function(X_scaled)
        self.if_score_min = float(np.percentile(if_raw, 1))
        self.if_score_max = float(np.percentile(if_raw, 99))

        if HAS_TENSORFLOW:
            self.autoencoder = _build_keras_autoencoder(X_scaled.shape[1])
            self.autoencoder.fit(X_scaled, X_scaled, epochs=25, batch_size=32, verbose=0)
            recon = self.autoencoder.predict(X_scaled, verbose=0)
            self.autoencoder_backend = "tensorflow.keras"
        else:
            self.autoencoder = MLPRegressor(
                hidden_layer_sizes=(6, 3, 6),
                max_iter=300,
                random_state=42,
            )
            self.autoencoder.fit(X_scaled, X_scaled)
            recon = self.autoencoder.predict(X_scaled)
            self.autoencoder_backend = "sklearn.MLPRegressor"

        mse = np.mean(np.square(X_scaled - recon), axis=1)
        self.ae_error_scale = float(max(np.percentile(mse, 95), 1e-4))
        self.is_trained = True

    def score_one(self, features: dict[str, float], threshold: float | None = None) -> dict[str, Any]:
        if not self.is_trained:
            self.fit()

        active_threshold = float(threshold if threshold is not None else self.threshold)
        vec = np.array([[float(features.get(col, 0.0)) for col in FEATURE_COLUMNS]], dtype=float)
        vec_scaled = self.scaler.transform(vec)

        # Isolation Forest: higher decision_function = more normal; invert to [0, 1] risk
        if_raw = float(self.iforest.decision_function(vec_scaled)[0])
        if_norm = float(np.clip((self.if_score_max - if_raw) / max(self.if_score_max - self.if_score_min, 1e-6), 0.0, 1.0))

        if HAS_TENSORFLOW:
            recon = self.autoencoder.predict(vec_scaled, verbose=0)
        else:
            recon = self.autoencoder.predict(vec_scaled)

        ae_mse = float(np.mean(np.square(vec_scaled - recon)))
        ae_norm = float(np.clip(ae_mse / (self.ae_error_scale * 2.0), 0.0, 1.0))

        combined_score = float(round(0.55 * if_norm + 0.45 * ae_norm, 4))
        is_suspicious = combined_score >= active_threshold

        # Feature-level explanation based on standardized deviations
        z_scores = np.abs(vec_scaled[0])
        top_idx = np.argsort(z_scores)[::-1][:3]
        reasons = []
        for idx in top_idx:
            if z_scores[idx] >= 2.0:
                reasons.append(f"{FEATURE_COLUMNS[idx]} deviates ({z_scores[idx]:.1f} std from baseline)")

        if not reasons:
            explanation = (
                "Unusual multivariate combination detected across transaction features."
                if is_suspicious
                else "Transaction features fall within normal baseline patterns."
            )
        else:
            explanation = "Flagged feature deviations: " + "; ".join(reasons)

        return {
            "status": "Suspicious" if is_suspicious else "Normal",
            "is_suspicious": bool(is_suspicious),
            "isolation_forest_score": round(if_raw, 4),
            "isolation_forest_risk": round(if_norm, 4),
            "autoencoder_error": round(ae_mse, 4),
            "autoencoder_risk": round(ae_norm, 4),
            "combined_score": combined_score,
            "threshold_used": active_threshold,
            "autoencoder_backend": self.autoencoder_backend,
            "explanation": explanation,
        }


detector = DualAnomalyDetector()
