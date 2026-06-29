#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

RECOGNITION_ROOT = Path(__file__).resolve().parents[1]
if str(RECOGNITION_ROOT) not in sys.path:
    sys.path.insert(0, str(RECOGNITION_ROOT))

from openisac_recognition.config import load_recognition_config  # noqa: E402
from openisac_recognition.features import FeatureExtractor  # noqa: E402
from openisac_recognition.recorder import DatasetRecorder  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Record OpenISAC sensing frames for recognition datasets.")
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--weather-label", default="unknown")
    parser.add_argument("--weather-source", default="manual")
    parser.add_argument("--bridge-present", choices=["unknown", "true", "false"], default="unknown")
    parser.add_argument("--scene-type", default="unknown")
    parser.add_argument("--site", default="")
    parser.add_argument("--distance-m", type=float, default=None)
    parser.add_argument("--view-angle", default="")
    parser.add_argument("--antenna-note", default="")
    parser.add_argument("--operator-note", default="")
    parser.add_argument("--environment-type", default="unknown")
    parser.add_argument("--room-type", default="unknown")
    parser.add_argument("--weather-exposure", default="unknown")
    parser.add_argument("--people-motion", default="unknown")
    parser.add_argument("--computer-density", default="unknown")
    parser.add_argument("--tx-rx-distance-m", type=float, default=None)
    parser.add_argument("--antenna-height-m", type=float, default=None)
    parser.add_argument("--antenna-direction", default="unknown")
    parser.add_argument("--window-state", default="unknown")
    parser.add_argument("--collection-goal", default="weather")
    parser.add_argument("--session-quality", default="usable")
    parser.add_argument("--negative-scene-note", default="")
    parser.add_argument("--mode", choices=["mono", "bi"], default=None)
    parser.add_argument("--sensing-port", type=int, default=None)
    parser.add_argument("--control-port", type=int, default=None)
    parser.add_argument("--max-frames", type=int, default=256)
    return parser.parse_args()


def build_session_labels(args: argparse.Namespace) -> dict[str, object]:
    return {
        "weather_label": args.weather_label,
        "weather_source": args.weather_source,
        "bridge_present": args.bridge_present,
        "scene_type": args.scene_type,
        "site": args.site,
        "distance_m": args.distance_m,
        "view_angle": args.view_angle,
        "antenna_note": args.antenna_note,
        "operator_note": args.operator_note,
        "environment_type": args.environment_type,
        "room_type": args.room_type,
        "weather_exposure": args.weather_exposure,
        "people_motion": args.people_motion,
        "computer_density": args.computer_density,
        "tx_rx_distance_m": args.tx_rx_distance_m,
        "antenna_height_m": args.antenna_height_m,
        "antenna_direction": args.antenna_direction,
        "window_state": args.window_state,
        "collection_goal": args.collection_goal,
        "session_quality": args.session_quality,
        "negative_scene_note": args.negative_scene_note,
    }


def main() -> int:
    from openisac_recognition.receiver import RecognitionReceiver

    args = parse_args()
    cfg = load_recognition_config(args.config)
    receiver_cfg = cfg["receiver"]
    if args.mode is not None:
        receiver_cfg["mode"] = args.mode
    if args.sensing_port is not None:
        receiver_cfg["sensing_port"] = args.sensing_port
    if args.control_port is not None:
        receiver_cfg["control_port"] = args.control_port

    args.output_dir.mkdir(parents=True, exist_ok=True)
    labels = build_session_labels(args)
    (args.output_dir / "labels.json").write_text(
        json.dumps(labels, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    recorder = DatasetRecorder(args.output_dir)
    extractor = FeatureExtractor(cfg.get("features", {}))
    receiver = RecognitionReceiver(receiver_cfg)
    for frame in receiver.iter_frames(max_frames=args.max_frames):
        _ = extractor.extract(frame)
        recorder.save(frame)
        print(f"saved frame={frame.frame_id} ch={frame.channel_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
