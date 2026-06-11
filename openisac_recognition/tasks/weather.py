from __future__ import annotations

from typing import Any

from ..types import RecognitionFrame, TaskPrediction


class WeatherRecognizer:
    def __init__(self, config: dict[str, Any] | None = None) -> None:
        cfg = config or {}
        self.min_confidence = float(cfg.get("min_confidence", 0.35))
        self.heavy_rain_cfar_density = float(cfg.get("heavy_rain_cfar_density", 0.015))
        self.heavy_rain_entropy = float(cfg.get("heavy_rain_entropy", 0.72))
        self.light_rain_cfar_density = float(cfg.get("light_rain_cfar_density", 0.004))
        self.fog_dynamic_range_db = float(cfg.get("fog_dynamic_range_db", 16.0))
        self.snow_entropy = float(cfg.get("snow_entropy", 0.62))

    def predict(self, frame: RecognitionFrame, features: dict[str, float]) -> TaskPrediction:
        del frame
        cfar_density = features.get("cfar_density_rolling_mean", features.get("cfar_density", 0.0))
        entropy = features.get("rd_entropy", 0.0)
        dynamic_range = features.get("dynamic_range_db", 0.0)
        rolling_std = features.get("mean_power_db_rolling_std", 0.0)
        low_doppler = features.get("low_doppler_energy_fraction", 0.0)

        scores = {
            "clear": 0.55,
            "light_rain": 0.0,
            "heavy_rain": 0.0,
            "fog": 0.0,
            "snow_or_sleet": 0.0,
        }

        if cfar_density >= self.heavy_rain_cfar_density or entropy >= self.heavy_rain_entropy:
            scores["heavy_rain"] += 0.55 + min(0.35, cfar_density * 8.0)
        if cfar_density >= self.light_rain_cfar_density:
            scores["light_rain"] += 0.45 + min(0.25, cfar_density * 12.0)
        if dynamic_range <= self.fog_dynamic_range_db and entropy >= 0.45:
            scores["fog"] += 0.45 + min(0.25, (self.fog_dynamic_range_db - dynamic_range) / 30.0)
        if entropy >= self.snow_entropy and rolling_std >= 0.5 and low_doppler < 0.6:
            scores["snow_or_sleet"] += 0.40 + min(0.25, rolling_std / 10.0)

        if cfar_density > 0.0 or entropy > 0.55:
            scores["clear"] -= min(0.35, cfar_density * 10.0 + max(0.0, entropy - 0.55))
        if dynamic_range > 24.0 and cfar_density < self.light_rain_cfar_density:
            scores["clear"] += 0.15

        label, score = max(scores.items(), key=lambda item: item[1])
        confidence = max(self.min_confidence, min(0.98, float(score)))
        if confidence < self.min_confidence:
            label = "unknown"

        return TaskPrediction(
            task="weather",
            label=label,
            confidence=confidence,
            model_type="heuristic_baseline",
            details={
                "cfar_density": cfar_density,
                "rd_entropy": entropy,
                "dynamic_range_db": dynamic_range,
                "mean_power_db_rolling_std": rolling_std,
                "low_doppler_energy_fraction": low_doppler,
                "note": "baseline heuristic; replace with trained model after labeled data collection",
            },
        )
