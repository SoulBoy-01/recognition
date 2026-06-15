from __future__ import annotations

from pathlib import Path
from typing import Any

import joblib
import numpy as np

from ..types import RecognitionFrame, TaskPrediction


class ClassicalModelRecognizer:
    def __init__(
        self,
        task: str,
        model_name: str,
        feature_names: list[str],
        labels: list[str],
        estimator: Any,
    ) -> None:
        self.task = task
        self.model_name = model_name
        self.feature_names = feature_names
        self.labels = labels
        self.estimator = estimator

    @classmethod
    def from_artifact(cls, path: str | Path) -> "ClassicalModelRecognizer":
        artifact = joblib.load(path)
        if not isinstance(artifact, dict):
            raise ValueError(f"Classical model artifact must be a dict: {path}")
        return cls(
            task=str(artifact.get("task", "")),
            model_name=str(artifact.get("model", "unknown")),
            feature_names=[str(item) for item in artifact.get("feature_names", [])],
            labels=[str(item) for item in artifact.get("labels", [])],
            estimator=artifact["estimator"],
        )

    def predict(self, frame: RecognitionFrame, features: dict[str, float]) -> TaskPrediction:
        del frame
        x = np.asarray(
            [[_safe_float(features.get(name, 0.0)) for name in self.feature_names]],
            dtype=np.float32,
        )
        raw_label = str(self.estimator.predict(x)[0])
        confidence = self._confidence(x, raw_label)
        return TaskPrediction(
            task=self.task,
            label=normalize_model_label(self.task, raw_label),
            confidence=confidence,
            model_type=f"classical:{self.model_name}",
            details={
                "raw_model_label": raw_label,
                "feature_names": self.feature_names,
                "labels": self.labels,
            },
        )

    def _confidence(self, x: np.ndarray, raw_label: str) -> float:
        if not hasattr(self.estimator, "predict_proba"):
            return 0.5
        probabilities = np.asarray(self.estimator.predict_proba(x), dtype=np.float64)
        if probabilities.ndim != 2 or probabilities.shape[0] == 0:
            return 0.5
        classes = [str(item) for item in getattr(self.estimator, "classes_", self.labels)]
        if raw_label in classes:
            idx = classes.index(raw_label)
            if idx < probabilities.shape[1]:
                return float(np.clip(probabilities[0, idx], 0.0, 1.0))
        return float(np.clip(np.max(probabilities[0]), 0.0, 1.0))


def normalize_model_label(task: str, label: str) -> str:
    if task == "weather" and label in {"light_rain", "heavy_rain", "snow_or_sleet"}:
        return "precipitation_or_clutter"
    if task == "bridge":
        if label in {"normal", "possible_deformation", "deformation_anomaly"}:
            return label
        if label in {
            "bridge_present",
            "bridge_like_static_structure",
            "bridge_absent",
            "no_bridge_evidence",
        }:
            return "unknown"
    return label or "unknown"


def _safe_float(value: Any) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0
    if not np.isfinite(number):
        return 0.0
    return number
