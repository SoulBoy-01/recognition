#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys

import numpy as np

RECOGNITION_ROOT = Path(__file__).resolve().parents[1]
if str(RECOGNITION_ROOT) not in sys.path:
    sys.path.insert(0, str(RECOGNITION_ROOT))

from openisac_recognition.models import ClassicalModelRecognizer  # noqa: E402
from openisac_recognition.types import RecognitionFrame, to_jsonable  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run a trained classical model on exported features.csv.")
    parser.add_argument("--features", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def row_to_features(row: dict[str, str]) -> dict[str, float]:
    features: dict[str, float] = {}
    for name, raw in row.items():
        if name in {
            "weather_label",
            "weather_source",
            "bridge_present",
            "bridge_deformation_label",
            "deformation_reference",
            "vibration_label",
            "scene_type",
            "site",
        }:
            continue
        try:
            value = float(raw)
        except (TypeError, ValueError):
            continue
        if np.isfinite(value):
            features[name] = value
    return features


def frame_id_from_row(row: dict[str, str], fallback: int) -> int:
    try:
        return int(float(row.get("frame_id", fallback)))
    except (TypeError, ValueError):
        return fallback


def run_prediction_file(features_path: Path, model_path: Path, output_path: Path) -> int:
    recognizer = ClassicalModelRecognizer.from_artifact(model_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with features_path.open("r", encoding="utf-8-sig", newline="") as input_handle:
        rows = csv.DictReader(input_handle)
        with output_path.open("w", encoding="utf-8") as output_handle:
            for index, row in enumerate(rows, start=1):
                frame = RecognitionFrame(
                    frame_id=frame_id_from_row(row, index),
                    matrix=np.zeros((1, 1), dtype=np.complex64),
                    metadata={"source": str(features_path)},
                )
                prediction = recognizer.predict(frame, row_to_features(row))
                output_handle.write(
                    json.dumps(
                        {
                            "frame_id": frame.frame_id,
                            "prediction": to_jsonable(prediction),
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
                count += 1
    return count


def main() -> int:
    args = parse_args()
    count = run_prediction_file(args.features, args.model, args.output)
    print(f"wrote {count} predictions to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
