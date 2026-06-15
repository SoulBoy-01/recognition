#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path
import sys

RECOGNITION_ROOT = Path(__file__).resolve().parents[1]
if str(RECOGNITION_ROOT) not in sys.path:
    sys.path.insert(0, str(RECOGNITION_ROOT))

from openisac_recognition.config import load_recognition_config  # noqa: E402
from openisac_recognition.features import FeatureExtractor  # noqa: E402
from openisac_recognition.fusion import TemporalFusion  # noqa: E402
from openisac_recognition.models import ClassicalModelRecognizer  # noqa: E402
from openisac_recognition.outputs import build_outputs  # noqa: E402
from openisac_recognition.receiver import RecognitionReceiver  # noqa: E402
from openisac_recognition.recorder import DatasetRecorder  # noqa: E402
from openisac_recognition.tasks import BridgeRecognizer, WeatherRecognizer  # noqa: E402
from openisac_recognition.types import RecognitionResult  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run OpenISAC weather and bridge-deformation sidecar.")
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--mode", choices=["mono", "bi"], default=None)
    parser.add_argument("--sensing-port", type=int, default=None)
    parser.add_argument("--control-host", default=None)
    parser.add_argument("--control-port", type=int, default=None)
    parser.add_argument("--output-json", type=Path, default=None)
    parser.add_argument("--output-jsonl", type=Path, default=None)
    parser.add_argument("--weather-model", type=Path, default=None)
    parser.add_argument("--bridge-model", type=Path, default=None)
    parser.add_argument("--max-frames", type=int, default=None)
    parser.add_argument("--print-every", type=int, default=1)
    parser.add_argument("--no-param-request", action="store_true")
    return parser.parse_args()


def build_task_recognizer(task: str, task_cfg: dict) -> object | None:
    if not task_cfg.get("enabled", True):
        return None
    artifact = str(task_cfg.get("artifact", "") or "").strip()
    model_type = str(task_cfg.get("model_type", "heuristic") or "heuristic").strip().lower()
    if artifact or model_type == "classical":
        if not artifact:
            raise RuntimeError(f"{task} model_type=classical requires an artifact path")
        recognizer = ClassicalModelRecognizer.from_artifact(artifact)
        if recognizer.task != task:
            raise RuntimeError(
                f"{task} recognizer received artifact for task={recognizer.task}: {artifact}"
            )
        return recognizer
    if task == "weather":
        return WeatherRecognizer(task_cfg)
    if task == "bridge":
        return BridgeRecognizer(task_cfg)
    raise ValueError(task)


def main() -> int:
    args = parse_args()
    cfg = load_recognition_config(args.config)
    receiver_cfg = cfg["receiver"]
    if args.mode is not None:
        receiver_cfg["mode"] = args.mode
    if args.sensing_port is not None:
        receiver_cfg["sensing_port"] = args.sensing_port
    if args.control_host is not None:
        receiver_cfg["control_host"] = args.control_host
    if args.control_port is not None:
        receiver_cfg["control_port"] = args.control_port
    if args.no_param_request:
        receiver_cfg["request_runtime_params"] = False
    if args.output_json is not None:
        cfg["outputs"]["json_latest"] = str(args.output_json)
    if args.output_jsonl is not None:
        cfg["outputs"]["jsonl"] = str(args.output_jsonl)
    if args.weather_model is not None:
        cfg["weather"]["model_type"] = "classical"
        cfg["weather"]["artifact"] = str(args.weather_model)
    if args.bridge_model is not None:
        cfg["bridge"]["model_type"] = "classical"
        cfg["bridge"]["artifact"] = str(args.bridge_model)

    extractor = FeatureExtractor(cfg.get("features", {}))
    weather = build_task_recognizer("weather", cfg.get("weather", {}))
    bridge = build_task_recognizer("bridge", cfg.get("bridge", {}))
    fusion = TemporalFusion(cfg.get("fusion", {}).get("window_frames", 8)) if cfg.get("fusion", {}).get("enabled", True) else None
    output = build_outputs(cfg.get("outputs", {}), print_every=args.print_every)
    recorder_cfg = cfg.get("recorder", {})
    recorder = None
    if recorder_cfg.get("enabled", False):
        recorder = DatasetRecorder(
            recorder_cfg.get("output_dir", "datasets/weather_bridge/sessions/manual_session"),
            recorder_cfg.get("save_every_n_frames", 1),
        )

    receiver = RecognitionReceiver(receiver_cfg)
    for frame in receiver.iter_frames(max_frames=args.max_frames):
        features = extractor.extract(frame)
        predictions = {}
        if weather is not None:
            pred = weather.predict(frame, features)
            predictions["weather"] = fusion.update(pred) if fusion is not None else pred
        if bridge is not None:
            pred = bridge.predict(frame, features)
            predictions["bridge"] = fusion.update(pred) if fusion is not None else pred
        result = RecognitionResult(
            frame_id=frame.frame_id,
            timestamp=frame.timestamp,
            channel_id=frame.channel_id,
            mode=frame.mode,
            features=features,
            predictions=predictions,
        )
        output.write(result)
        if recorder is not None:
            recorder.save(frame, result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
