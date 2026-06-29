from __future__ import annotations

from pathlib import Path
from typing import Any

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
        try:
            import joblib
        except ModuleNotFoundError as exc:
            raise RuntimeError(
                "Missing joblib dependency; install requirements.txt first"
            ) from exc

        artifact = joblib.load(path)
        if not isinstance(artifact, dict):
            raise RuntimeError(f"Model artifact must be a dict: {path}")

        task = str(artifact.get("task", "")).strip()
        model_name = str(artifact.get("model", "unknown")).strip() or "unknown"
        feature_names = [str(name) for name in artifact.get("feature_names", [])]
        labels = [str(label) for label in artifact.get("labels", [])]
        estimator = artifact.get("estimator")

        if not task:
            raise RuntimeError(f"Model artifact missing task: {path}")
        if not feature_names:
            raise RuntimeError(f"Model artifact missing feature_names: {path}")
        if estimator is None:
            raise RuntimeError(f"Model artifact missing estimator: {path}")

        return cls(task, model_name, feature_names, labels, estimator)

    def predict(self, frame: RecognitionFrame, features: dict[str, float]) -> TaskPrediction:
        del frame
        values = [self._feature_value(features.get(name, 0.0)) for name in self.feature_names]
        x = np.asarray([values], dtype=np.float32)
        raw_label = str(self.estimator.predict(x)[0])
        label = self._normalize_output_label(raw_label)
        confidence = self._confidence_for_label(x, raw_label)

        return TaskPrediction(
            task=self.task,
            label=label,
            confidence=max(0.0, min(1.0, confidence)),
            model_type=f"classical:{self.model_name}",
            details={
                "raw_model_label": raw_label,
                "feature_names": self.feature_names,
            },
        )

    @staticmethod
    def _feature_value(value: object) -> float:
        try:
            number = float(value)
        except (TypeError, ValueError):
            return 0.0
        if not np.isfinite(number):
            return 0.0
        return number

    def _normalize_output_label(self, label: str) -> str:
        if self.task == "weather" and label in {"light_rain", "heavy_rain", "snow_or_sleet"}:
            return "precipitation_or_clutter"
        if self.task == "bridge":
            if label == "bridge_present":
                return "bridge_like_static_structure"
            if label == "bridge_absent":
                return "no_bridge_evidence"
        return label or "unknown"

    def _confidence_for_label(self, x: np.ndarray, raw_label: str) -> float:
        if not hasattr(self.estimator, "predict_proba"):
            return 1.0
        probabilities = np.asarray(self.estimator.predict_proba(x)[0], dtype=float)
        classes = [str(item) for item in getattr(self.estimator, "classes_", [])]
        if raw_label in classes:
            return float(probabilities[classes.index(raw_label)])
        if probabilities.size:
            return float(np.max(probabilities))
        return 1.0
