from __future__ import annotations

from typing import Any

from ..types import RecognitionFrame, TaskPrediction


class BridgeRecognizer:
    def __init__(self, config: dict[str, Any] | None = None) -> None:
        cfg = config or {}
        self.min_confidence = float(cfg.get("min_confidence", 0.35))
        self.static_energy_threshold = float(cfg.get("static_energy_threshold", 0.35))
        self.cfar_cluster_threshold = int(cfg.get("cfar_cluster_threshold", 1))
        self.strong_scatterer_db = float(cfg.get("strong_scatterer_db", 12.0))

    def predict(self, frame: RecognitionFrame, features: dict[str, float]) -> TaskPrediction:
        metadata = frame.metadata or {}
        clusters = list(metadata.get("target_clusters") or [])
        low_doppler = features.get("low_doppler_energy_fraction", 0.0)
        cluster_count = features.get("target_cluster_count", float(len(clusters)))
        dynamic_range = features.get("dynamic_range_db", 0.0)
        high_power_density = features.get("high_power_density", 0.0)

        score = 0.15
        if low_doppler >= self.static_energy_threshold:
            score += min(0.35, low_doppler * 0.45)
        if cluster_count >= self.cfar_cluster_threshold:
            score += min(0.25, 0.08 * cluster_count)
        if dynamic_range >= self.strong_scatterer_db:
            score += min(0.20, (dynamic_range - self.strong_scatterer_db) / 80.0)
        if high_power_density > 0.0:
            score += min(0.10, high_power_density * 2.0)

        present = score >= self.min_confidence
        label = "bridge_like_static_structure" if present else "no_bridge_evidence"
        objects: list[dict[str, Any]] = []
        for idx, cluster in enumerate(clusters[:16]):
            objects.append({
                "type": "static_scatterer",
                "index": idx,
                "range_idx": int(cluster.get("peak_range_idx", 0)),
                "doppler_idx": int(cluster.get("peak_doppler_idx", 0)),
                "score": float(cluster.get("peak_strength_db", 0.0)),
                "cluster_size": int(cluster.get("cluster_size", 0)),
            })

        return TaskPrediction(
            task="bridge",
            label=label,
            confidence=max(self.min_confidence, min(0.98, score)),
            model_type="heuristic_baseline",
            details={
                "present": present,
                "low_doppler_energy_fraction": low_doppler,
                "target_cluster_count": cluster_count,
                "dynamic_range_db": dynamic_range,
                "high_power_density": high_power_density,
                "note": "baseline static-structure heuristic; needs site-labeled bridge data",
            },
            objects=objects,
        )
