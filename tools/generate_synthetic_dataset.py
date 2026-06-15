#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys

import numpy as np

RECOGNITION_ROOT = Path(__file__).resolve().parents[1]
if str(RECOGNITION_ROOT) not in sys.path:
    sys.path.insert(0, str(RECOGNITION_ROOT))

from openisac_recognition.features import FeatureExtractor  # noqa: E402
from openisac_recognition.fusion import TemporalFusion  # noqa: E402
from openisac_recognition.recorder import DatasetRecorder  # noqa: E402
from openisac_recognition.tasks import BridgeRecognizer, WeatherRecognizer  # noqa: E402
from openisac_recognition.types import RecognitionFrame, RecognitionResult  # noqa: E402


SESSION_SPECS = [
    {
        "name": "weather_clear_synthetic_001",
        "weather_label": "clear",
        "bridge_present": "false",
        "bridge_deformation_label": "unknown",
        "scene_type": "open_area",
        "kind": "clear",
    },
    {
        "name": "weather_precipitation_synthetic_001",
        "weather_label": "precipitation_or_clutter",
        "bridge_present": "false",
        "bridge_deformation_label": "unknown",
        "scene_type": "road",
        "kind": "precipitation",
    },
    {
        "name": "bridge_normal_synthetic_001",
        "weather_label": "clear",
        "bridge_present": "true",
        "bridge_deformation_label": "normal",
        "scene_type": "bridge",
        "kind": "bridge_normal",
    },
    {
        "name": "bridge_deformation_synthetic_001",
        "weather_label": "clear",
        "bridge_present": "true",
        "bridge_deformation_label": "deformation_anomaly",
        "scene_type": "bridge",
        "kind": "bridge_deformation",
    },
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate a small synthetic weather and bridge-deformation dataset."
    )
    parser.add_argument("--output-dir", type=Path, default=Path("datasets/weather_bridge"))
    parser.add_argument("--frames-per-session", type=int, default=64)
    parser.add_argument("--rows", type=int, default=32)
    parser.add_argument("--cols", type=int, default=64)
    parser.add_argument("--seed", type=int, default=20260609)
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def base_noise(rng: np.random.Generator, rows: int, cols: int, scale: float = 0.05) -> np.ndarray:
    return (
        scale * rng.standard_normal((rows, cols))
        + 1j * scale * rng.standard_normal((rows, cols))
    ).astype(np.complex64)


def make_matrix(kind: str, rng: np.random.Generator, rows: int, cols: int, index: int) -> np.ndarray:
    matrix = base_noise(rng, rows, cols)
    center_doppler = rows // 2
    if kind == "clear":
        matrix[center_doppler, cols // 4] += 0.6 + 0.05j
    elif kind == "precipitation":
        clutter = 0.18 * rng.standard_normal((rows, cols)) + 1j * 0.18 * rng.standard_normal((rows, cols))
        matrix += clutter.astype(np.complex64)
        hit_count = max(8, cols // 2)
        for _ in range(hit_count):
            r = int(rng.integers(0, rows))
            c = int(rng.integers(0, cols))
            matrix[r, c] += rng.uniform(0.4, 1.0) + 0.05j
    elif kind in {"bridge_normal", "bridge_deformation"}:
        for offset, strength in [(-2, 2.4), (0, 3.0), (2, 2.1)]:
            r = min(rows - 1, max(0, center_doppler + offset))
            start = max(0, cols // 3 - 2)
            end = min(cols, cols // 3 + 10)
            matrix[r, start:end] += strength + 0.1j
        matrix[center_doppler, cols // 2] += 4.0 + 0.2j
        if kind == "bridge_deformation":
            phase = 0.25 * index
            matrix[center_doppler, cols // 3: cols // 3 + 10] *= np.exp(1j * phase)
            matrix[min(rows - 1, center_doppler + 1), cols // 2] += (1.0 + 0.1j) * np.sin(index / 2.0)
    else:
        raise ValueError(f"Unknown synthetic kind: {kind}")
    return matrix.astype(np.complex64)


def make_metadata(kind: str, rows: int, cols: int) -> dict:
    if kind in {"bridge_normal", "bridge_deformation"}:
        clusters = [
            {
                "peak_range_idx": cols // 3,
                "peak_doppler_idx": rows // 2,
                "peak_strength_db": 18.0,
                "cluster_size": 10,
            },
            {
                "peak_range_idx": cols // 2,
                "peak_doppler_idx": rows // 2,
                "peak_strength_db": 22.0,
                "cluster_size": 3,
            },
        ]
    else:
        clusters = []
    points = [
        [int(cluster["peak_doppler_idx"]), int(cluster["peak_range_idx"])]
        for cluster in clusters
    ]
    return {
        "cfar_points": np.asarray(points, dtype=np.int32).reshape((-1, 2)) if points else np.empty((0, 2), dtype=np.int32),
        "cfar_hits": len(points),
        "cfar_shown_hits": len(points),
        "cfar_stats": {},
        "target_clusters": clusters,
        "md_spectrum": np.asarray([0.1, 0.3, 0.2], dtype=np.float32) if kind == "bridge_deformation" else None,
    }


def write_labels(session_dir: Path, spec: dict) -> None:
    bridge_label = spec["bridge_deformation_label"]
    if bridge_label == "normal":
        deformation_reference = "baseline"
        displacement_mm: float | None = 0.0
        vibration_label = "stable"
    elif bridge_label == "deformation_anomaly":
        deformation_reference = "synthetic_changed"
        displacement_mm = None
        vibration_label = "abnormal"
    else:
        deformation_reference = "unknown"
        displacement_mm = None
        vibration_label = "unknown"

    labels = {
        "weather_label": spec["weather_label"],
        "weather_source": "synthetic",
        "bridge_present": spec["bridge_present"],
        "bridge_deformation_label": bridge_label,
        "deformation_reference": deformation_reference,
        "displacement_mm": displacement_mm,
        "vibration_label": vibration_label,
        "scene_type": spec["scene_type"],
        "site": "synthetic",
        "distance_m": None,
        "view_angle": "synthetic",
        "antenna_note": "synthetic data for pipeline validation only",
        "operator_note": "Do not use synthetic metrics as real recognition accuracy.",
    }
    session_dir.mkdir(parents=True, exist_ok=True)
    (session_dir / "labels.json").write_text(
        json.dumps(labels, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def record_session(root: Path, spec: dict, args: argparse.Namespace, seed: int) -> None:
    session_dir = root / "sessions" / spec["name"]
    if session_dir.exists() and args.overwrite:
        shutil.rmtree(session_dir)
    write_labels(session_dir, spec)
    recorder = DatasetRecorder(session_dir)
    extractor = FeatureExtractor({"history_frames": 8})
    weather = WeatherRecognizer()
    bridge = BridgeRecognizer()
    fusion = TemporalFusion(window_frames=4)
    rng = np.random.default_rng(seed)
    for index in range(args.frames_per_session):
        matrix = make_matrix(spec["kind"], rng, args.rows, args.cols, index)
        metadata = make_metadata(spec["kind"], args.rows, args.cols)
        frame = RecognitionFrame(
            frame_id=index,
            matrix=matrix,
            runtime_params={"synthetic": True, "rows": args.rows, "cols": args.cols},
            metadata=metadata,
            channel_id=0,
            mode="mono",
        )
        features = extractor.extract(frame)
        weather_pred = fusion.update(weather.predict(frame, features))
        bridge_pred = fusion.update(bridge.predict(frame, features))
        result = RecognitionResult(
            frame_id=frame.frame_id,
            timestamp=frame.timestamp,
            channel_id=frame.channel_id,
            mode=frame.mode,
            features=features,
            predictions={"weather": weather_pred, "bridge": bridge_pred},
        )
        recorder.save(frame, result)


def main() -> int:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for idx, spec in enumerate(SESSION_SPECS):
        record_session(args.output_dir, spec, args, args.seed + idx)
    print(f"generated {len(SESSION_SPECS)} synthetic session(s) under {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
