#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys
from typing import Any

import numpy as np

RECOGNITION_ROOT = Path(__file__).resolve().parents[1]
if str(RECOGNITION_ROOT) not in sys.path:
    sys.path.insert(0, str(RECOGNITION_ROOT))

from openisac_recognition.config import load_recognition_config  # noqa: E402
from openisac_recognition.features import FeatureExtractor  # noqa: E402
from openisac_recognition.types import RecognitionFrame  # noqa: E402


BASE_COLUMNS = [
    "session",
    "frame_id",
    "channel_id",
    "mode",
    "timestamp",
    "weather_label",
    "weather_source",
    "bridge_present",
    "scene_type",
    "site",
    "environment_type",
    "room_type",
    "weather_exposure",
    "people_motion",
    "computer_density",
    "tx_rx_distance_m",
    "antenna_height_m",
    "antenna_direction",
    "window_state",
    "collection_goal",
    "session_quality",
    "negative_scene_note",
    "distance_m",
    "view_angle",
    "antenna_note",
    "operator_note",
]

FEATURE_COLUMNS = [
    "rows",
    "cols",
    "mean_power_db",
    "median_power_db",
    "noise_floor_db",
    "high_power_db",
    "max_power_db",
    "dynamic_range_db",
    "rd_entropy",
    "high_power_density",
    "low_doppler_energy_fraction",
    "cfar_hits",
    "cfar_density",
    "target_cluster_count",
    "micro_doppler_energy",
    "mean_power_db_rolling_std",
    "cfar_density_rolling_mean",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export recorded ISAC recognition sessions to a feature CSV."
    )
    parser.add_argument("--session-dir", type=Path, default=None, help="Single session directory.")
    parser.add_argument("--dataset-dir", type=Path, default=None, help="Dataset root containing sessions/.")
    parser.add_argument("--config", type=Path, default=None, help="Recognition YAML config.")
    parser.add_argument("--output", type=Path, required=True, help="Output CSV path.")
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object: {path}")
    return data


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            data = json.loads(line)
            if not isinstance(data, dict):
                raise ValueError(f"Expected JSON object line in {path}")
            rows.append(data)
    return rows


def discover_sessions(session_dir: Path | None, dataset_dir: Path | None) -> list[Path]:
    if session_dir is not None:
        if not (session_dir / "manifest.jsonl").exists():
            raise FileNotFoundError(session_dir / "manifest.jsonl")
        return [session_dir]
    if dataset_dir is None:
        raise ValueError("Provide --session-dir or --dataset-dir")
    sessions_root = dataset_dir / "sessions"
    if sessions_root.exists():
        candidates = [path for path in sessions_root.iterdir() if path.is_dir()]
    else:
        candidates = [path for path in dataset_dir.iterdir() if path.is_dir()]
    sessions = sorted(path for path in candidates if (path / "manifest.jsonl").exists())
    if not sessions:
        raise FileNotFoundError(f"No session manifest.jsonl found under {dataset_dir}")
    return sessions


def features_from_result(manifest_row: dict[str, Any]) -> dict[str, float] | None:
    result = manifest_row.get("result")
    if not isinstance(result, dict):
        return None
    features = result.get("features")
    if not isinstance(features, dict):
        return None
    return {str(key): float(value) for key, value in features.items() if is_number(value)}


def is_number(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    try:
        number = float(value)
    except (TypeError, ValueError):
        return False
    return bool(np.isfinite(number))


def frame_from_npz(session_dir: Path, manifest_row: dict[str, Any]) -> RecognitionFrame:
    frame_path = session_dir / str(manifest_row["frame_path"])
    if not frame_path.exists():
        raise FileNotFoundError(frame_path)
    with np.load(frame_path, allow_pickle=False) as data:
        matrix = np.asarray(data["matrix"])
        frame_id = int(np.asarray(data["frame_id"]).ravel()[0])
        channel_id = int(np.asarray(data["channel_id"]).ravel()[0])
    return RecognitionFrame(
        frame_id=frame_id,
        matrix=matrix,
        runtime_params=dict(manifest_row.get("runtime_params") or {}),
        metadata=dict(manifest_row.get("metadata") or {}),
        channel_id=channel_id,
        mode=str(manifest_row.get("mode", "mono")),
        timestamp=str(manifest_row.get("timestamp", "")),
    )


def export_session(session_dir: Path, extractor: FeatureExtractor) -> list[dict[str, Any]]:
    labels = load_json(session_dir / "labels.json")
    manifest_rows = load_jsonl(session_dir / "manifest.jsonl")
    output_rows: list[dict[str, Any]] = []
    for manifest_row in manifest_rows:
        features = features_from_result(manifest_row)
        if features is None:
            frame = frame_from_npz(session_dir, manifest_row)
            features = extractor.extract(frame)
        row: dict[str, Any] = {
            "session": session_dir.name,
            "frame_id": manifest_row.get("frame_id", ""),
            "channel_id": manifest_row.get("channel_id", ""),
            "mode": manifest_row.get("mode", ""),
            "timestamp": manifest_row.get("timestamp", ""),
            "weather_label": labels.get("weather_label", "unknown"),
            "weather_source": labels.get("weather_source", ""),
            "bridge_present": labels.get("bridge_present", "unknown"),
            "scene_type": labels.get("scene_type", ""),
            "site": labels.get("site", ""),
            "environment_type": labels.get("environment_type", "unknown"),
            "room_type": labels.get("room_type", "unknown"),
            "weather_exposure": labels.get("weather_exposure", "unknown"),
            "people_motion": labels.get("people_motion", "unknown"),
            "computer_density": labels.get("computer_density", "unknown"),
            "tx_rx_distance_m": labels.get("tx_rx_distance_m", ""),
            "antenna_height_m": labels.get("antenna_height_m", ""),
            "antenna_direction": labels.get("antenna_direction", "unknown"),
            "window_state": labels.get("window_state", "unknown"),
            "collection_goal": labels.get("collection_goal", ""),
            "session_quality": labels.get("session_quality", ""),
            "negative_scene_note": labels.get("negative_scene_note", ""),
            "distance_m": labels.get("distance_m", ""),
            "view_angle": labels.get("view_angle", ""),
            "antenna_note": labels.get("antenna_note", ""),
            "operator_note": labels.get("operator_note", ""),
        }
        for name in FEATURE_COLUMNS:
            row[name] = features.get(name, "")
        output_rows.append(row)
    return output_rows


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = BASE_COLUMNS + FEATURE_COLUMNS
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    args = parse_args()
    cfg = load_recognition_config(args.config)
    sessions = discover_sessions(args.session_dir, args.dataset_dir)
    rows: list[dict[str, Any]] = []
    for session in sessions:
        extractor = FeatureExtractor(cfg.get("features", {}))
        rows.extend(export_session(session, extractor))
    if not rows:
        raise RuntimeError("No feature rows exported")
    write_csv(args.output, rows)
    print(f"exported {len(rows)} rows from {len(sessions)} session(s) to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
