from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml


DEFAULT_CONFIG: dict[str, Any] = {
    "receiver": {
        "mode": "mono",
        "bind_ip": "0.0.0.0",
        "sensing_port": 8888,
        "control_host": "127.0.0.1",
        "control_port": 9999,
        "socket_timeout_s": 0.5,
        "params_request_interval_s": 1.0,
        "request_runtime_params": True,
    },
    "features": {
        "history_frames": 32,
        "low_doppler_half_width": 2,
        "high_power_percentile": 95,
    },
    "weather": {
        "enabled": True,
        "model_type": "heuristic",
        "artifact": "",
        "min_confidence": 0.35,
        "heavy_rain_cfar_density": 0.015,
        "heavy_rain_entropy": 0.72,
        "light_rain_cfar_density": 0.004,
        "fog_dynamic_range_db": 16.0,
        "snow_entropy": 0.62,
    },
    "bridge": {
        "enabled": True,
        "model_type": "heuristic",
        "artifact": "",
        "min_confidence": 0.50,
        "possible_threshold": 0.30,
        "anomaly_threshold": 0.55,
        "phase_drift_threshold_rad": 0.20,
        "range_profile_change_threshold": 0.20,
        "vibration_energy_threshold": 0.10,
        "low_doppler_instability_threshold": 0.05,
        "power_instability_threshold_db": 0.50,
    },
    "fusion": {
        "enabled": True,
        "window_frames": 8,
    },
    "outputs": {
        "console": True,
        "json_latest": "reports/recognition_latest.json",
        "jsonl": "",
    },
    "recorder": {
        "enabled": False,
        "output_dir": "datasets/weather_bridge/sessions/manual_session",
        "save_every_n_frames": 1,
    },
}


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = deepcopy(base)
    for key, value in override.items():
        if (
            isinstance(value, dict)
            and isinstance(merged.get(key), dict)
        ):
            merged[key] = deep_merge(merged[key], value)
        else:
            merged[key] = deepcopy(value)
    return merged


def load_yaml_file(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(path)
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Config file must contain a YAML mapping: {path}")
    return data


def load_recognition_config(path: str | Path | None = None) -> dict[str, Any]:
    config = deepcopy(DEFAULT_CONFIG)
    if path is None or str(path).strip() == "":
        return config
    return deep_merge(config, load_yaml_file(Path(path)))
