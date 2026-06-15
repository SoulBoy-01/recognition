from __future__ import annotations

from typing import Any

from ..types import RecognitionFrame, TaskPrediction


class BridgeRecognizer:
    def __init__(self, config: dict[str, Any] | None = None) -> None:
        cfg = config or {}
        self.min_confidence = float(cfg.get("min_confidence", 0.50))
        self.possible_threshold = float(cfg.get("possible_threshold", 0.30))
        self.anomaly_threshold = float(cfg.get("anomaly_threshold", 0.55))
        self.phase_drift_threshold_rad = float(cfg.get("phase_drift_threshold_rad", 0.20))
        self.range_profile_change_threshold = float(cfg.get("range_profile_change_threshold", 0.20))
        self.vibration_energy_threshold = float(cfg.get("vibration_energy_threshold", 0.10))
        self.low_doppler_instability_threshold = float(cfg.get("low_doppler_instability_threshold", 0.05))
        self.power_instability_threshold_db = float(cfg.get("power_instability_threshold_db", 0.50))

    def predict(self, frame: RecognitionFrame, features: dict[str, float]) -> TaskPrediction:
        metadata = frame.metadata or {}
        clusters = list(metadata.get("target_clusters") or [])
        phase_drift = float(features.get("phase_delta_mean_abs_rad", 0.0))
        range_change = float(features.get("range_profile_change", 0.0))
        vibration_energy = float(features.get("micro_doppler_energy", 0.0))
        low_doppler_instability = float(features.get("low_doppler_energy_rolling_std", 0.0))
        power_instability = float(features.get("mean_power_db_rolling_std", 0.0))
        dynamic_range_instability = float(features.get("dynamic_range_db_rolling_std", 0.0))
        phase_coherence = float(features.get("phase_coherence", 0.0))

        score = 0.0
        score += min(0.30, _excess_ratio(phase_drift, self.phase_drift_threshold_rad) * 0.30)
        score += min(0.25, _excess_ratio(range_change, self.range_profile_change_threshold) * 0.25)
        score += min(0.20, _excess_ratio(vibration_energy, self.vibration_energy_threshold) * 0.20)
        score += min(0.15, _excess_ratio(low_doppler_instability, self.low_doppler_instability_threshold) * 0.15)
        score += min(0.10, _excess_ratio(power_instability, self.power_instability_threshold_db) * 0.10)
        score += min(0.08, _excess_ratio(dynamic_range_instability, self.power_instability_threshold_db) * 0.08)
        score = min(0.98, score)

        if score >= self.anomaly_threshold:
            label = "deformation_anomaly"
            confidence = max(self.min_confidence, score)
        elif score >= self.possible_threshold:
            label = "possible_deformation"
            confidence = max(self.min_confidence, score)
        else:
            label = "normal"
            confidence = max(self.min_confidence, 1.0 - score)

        objects: list[dict[str, Any]] = []
        for idx, cluster in enumerate(clusters[:16]):
            objects.append({
                "type": "monitored_scatterer",
                "index": idx,
                "range_idx": int(cluster.get("peak_range_idx", 0)),
                "doppler_idx": int(cluster.get("peak_doppler_idx", 0)),
                "score": float(cluster.get("peak_strength_db", 0.0)),
                "cluster_size": int(cluster.get("cluster_size", 0)),
            })

        return TaskPrediction(
            task="bridge",
            label=label,
            confidence=min(0.98, confidence),
            model_type="heuristic_deformation_baseline",
            details={
                "deformation_score": score,
                "phase_drift_rad": phase_drift,
                "range_profile_change": range_change,
                "vibration_energy": vibration_energy,
                "low_doppler_instability": low_doppler_instability,
                "power_instability_db": power_instability,
                "dynamic_range_instability_db": dynamic_range_instability,
                "phase_coherence": phase_coherence,
                "note": "baseline bridge-deformation heuristic; needs site baseline and deformation labels",
            },
            objects=objects,
        )


def _excess_ratio(value: float, threshold: float) -> float:
    if threshold <= 0.0:
        return max(0.0, value)
    return max(0.0, value - threshold) / threshold
