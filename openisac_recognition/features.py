from __future__ import annotations

from collections import deque
from typing import Any

import numpy as np

from .types import RecognitionFrame


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        out = float(value)
    except Exception:
        return default
    if not np.isfinite(out):
        return default
    return out


def power_db(matrix: np.ndarray) -> np.ndarray:
    arr = np.asarray(matrix)
    if arr.size == 0:
        return np.empty((0, 0), dtype=np.float32)
    if np.iscomplexobj(arr):
        power = np.abs(arr).astype(np.float32) ** 2
    else:
        power = np.abs(arr).astype(np.float32)
    return (10.0 * np.log10(np.maximum(power, 1e-12))).astype(np.float32)


def normalized_entropy(values: np.ndarray) -> float:
    flat = np.asarray(values, dtype=np.float64).ravel()
    if flat.size == 0:
        return 0.0
    flat = flat - np.nanmin(flat)
    flat = np.maximum(flat, 0.0)
    total = float(np.nansum(flat))
    if total <= 0.0:
        return 0.0
    prob = flat / total
    prob = prob[prob > 0.0]
    entropy = -float(np.sum(prob * np.log(prob)))
    return entropy / np.log(float(flat.size)) if flat.size > 1 else 0.0


class FeatureExtractor:
    def __init__(self, config: dict[str, Any] | None = None) -> None:
        cfg = config or {}
        self.history_frames = int(cfg.get("history_frames", 32))
        self.low_doppler_half_width = int(cfg.get("low_doppler_half_width", 2))
        self.high_power_percentile = float(cfg.get("high_power_percentile", 95))
        self._history: deque[dict[str, float]] = deque(maxlen=max(1, self.history_frames))

    def extract(self, frame: RecognitionFrame) -> dict[str, float]:
        db = power_db(frame.matrix)
        if db.size == 0:
            features = self._empty_features()
            self._history.append(features)
            return features

        finite = db[np.isfinite(db)]
        if finite.size == 0:
            features = self._empty_features()
            self._history.append(features)
            return features

        rows, cols = db.shape[:2]
        mean_db = float(np.mean(finite))
        median_db = float(np.median(finite))
        noise_floor_db = float(np.percentile(finite, 10))
        high_db = float(np.percentile(finite, self.high_power_percentile))
        max_db = float(np.max(finite))
        dynamic_range_db = max_db - noise_floor_db
        entropy = normalized_entropy(db)
        high_mask = db >= high_db
        high_density = float(np.count_nonzero(high_mask)) / float(db.size)

        if rows > 0:
            center = rows // 2
            lo = max(0, center - self.low_doppler_half_width)
            hi = min(rows, center + self.low_doppler_half_width + 1)
            linear = np.maximum(10.0 ** (db / 10.0), 1e-12)
            total_energy = float(np.sum(linear))
            low_doppler_energy = float(np.sum(linear[lo:hi, :]))
            low_doppler_fraction = low_doppler_energy / total_energy if total_energy > 0.0 else 0.0
        else:
            low_doppler_fraction = 0.0

        metadata = frame.metadata or {}
        cfar_hits = _safe_float(metadata.get("cfar_hits", 0.0))
        cfar_points = metadata.get("cfar_points")
        if cfar_points is not None:
            cfar_point_count = float(np.asarray(cfar_points).reshape((-1, 2)).shape[0])
        else:
            cfar_point_count = cfar_hits
        target_clusters = metadata.get("target_clusters") or []
        md_spectrum = metadata.get("md_spectrum")
        md_energy = 0.0
        if md_spectrum is not None:
            md_arr = np.asarray(md_spectrum)
            if md_arr.size:
                md_energy = float(np.mean(np.abs(md_arr)))

        cfar_density = cfar_point_count / float(max(1, rows * cols))
        features = {
            "rows": float(rows),
            "cols": float(cols),
            "mean_power_db": mean_db,
            "median_power_db": median_db,
            "noise_floor_db": noise_floor_db,
            "high_power_db": high_db,
            "max_power_db": max_db,
            "dynamic_range_db": dynamic_range_db,
            "rd_entropy": float(entropy),
            "high_power_density": high_density,
            "low_doppler_energy_fraction": float(low_doppler_fraction),
            "cfar_hits": float(cfar_hits),
            "cfar_density": float(cfar_density),
            "target_cluster_count": float(len(target_clusters)),
            "micro_doppler_energy": float(md_energy),
        }
        self._history.append(features)
        return self._add_history_features(features)

    def _add_history_features(self, features: dict[str, float]) -> dict[str, float]:
        if len(self._history) <= 1:
            features["mean_power_db_rolling_std"] = 0.0
            features["cfar_density_rolling_mean"] = features.get("cfar_density", 0.0)
            return features
        means = np.asarray([item.get("mean_power_db", 0.0) for item in self._history], dtype=np.float64)
        cfar = np.asarray([item.get("cfar_density", 0.0) for item in self._history], dtype=np.float64)
        features["mean_power_db_rolling_std"] = float(np.std(means))
        features["cfar_density_rolling_mean"] = float(np.mean(cfar))
        return features

    @staticmethod
    def _empty_features() -> dict[str, float]:
        return {
            "rows": 0.0,
            "cols": 0.0,
            "mean_power_db": 0.0,
            "median_power_db": 0.0,
            "noise_floor_db": 0.0,
            "high_power_db": 0.0,
            "max_power_db": 0.0,
            "dynamic_range_db": 0.0,
            "rd_entropy": 0.0,
            "high_power_density": 0.0,
            "low_doppler_energy_fraction": 0.0,
            "cfar_hits": 0.0,
            "cfar_density": 0.0,
            "target_cluster_count": 0.0,
            "micro_doppler_energy": 0.0,
            "mean_power_db_rolling_std": 0.0,
            "cfar_density_rolling_mean": 0.0,
        }
