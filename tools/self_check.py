#!/usr/bin/env python3
from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys
import tempfile

import numpy as np

RECOGNITION_ROOT = Path(__file__).resolve().parents[1]
if str(RECOGNITION_ROOT) not in sys.path:
    sys.path.insert(0, str(RECOGNITION_ROOT))

from openisac_recognition.features import FeatureExtractor  # noqa: E402
from openisac_recognition.fusion import TemporalFusion  # noqa: E402
from openisac_recognition.outputs import JsonlOutput, LatestJsonOutput  # noqa: E402
from openisac_recognition.protocol_adapter import (  # noqa: E402
    CHUNK_HEADER_STRUCT,
    ProtocolAdapter,
    sensing_proto,
)
from openisac_recognition.recorder import DatasetRecorder  # noqa: E402
from openisac_recognition.tasks import BridgeRecognizer, WeatherRecognizer  # noqa: E402
from openisac_recognition.types import RecognitionResult, to_jsonable  # noqa: E402


def build_params_packet(rows: int, cols: int) -> bytes:
    return sensing_proto.PARAMS_PACKET_STRUCT.pack(
        sensing_proto.CTRL_HEADER,
        sensing_proto.PARAMS_COMMAND,
        5,
        0,
        sensing_proto.FRAME_FORMAT_DENSE_CHANNEL_BUFFER,
        rows,
        cols,
        rows,
        cols,
        rows,
        cols,
        rows,
        0,
        sensing_proto.WIRE_DATA_FORMAT_COMPLEX_FLOAT32,
        1,
        1,
        7500,
        2,
        2,
    )


def build_single_chunk(frame_id: int, payload: bytes, metadata: bool = False) -> bytes:
    total = 1 | (0x80000000 if metadata else 0)
    return CHUNK_HEADER_STRUCT.pack(frame_id, total, 0) + payload


def make_synthetic_matrix(rows: int, cols: int) -> np.ndarray:
    rng = np.random.default_rng(42)
    matrix = (
        0.05 * rng.standard_normal((rows, cols))
        + 1j * 0.05 * rng.standard_normal((rows, cols))
    ).astype(np.complex64)
    matrix[rows // 2, 3:7] += (3.0 + 0.2j)
    matrix[:, cols // 2] += (0.2 + 0.05j)
    return matrix


def main() -> int:
    rows, cols = 8, 16
    matrix = make_synthetic_matrix(rows, cols)
    adapter = ProtocolAdapter(mode="mono")
    adapter.observe_datagram(build_params_packet(rows, cols), ("127.0.0.1", 9999))
    frames = adapter.observe_datagram(
        build_single_chunk(123, matrix.astype(np.complex64).tobytes()),
        ("127.0.0.1", 8888),
    )
    assert len(frames) == 1, f"expected 1 decoded frame, got {len(frames)}"
    frame = frames[0]
    assert frame.matrix.shape == (rows, cols), frame.matrix.shape
    assert np.iscomplexobj(frame.matrix)

    extractor = FeatureExtractor({"history_frames": 4})
    features = extractor.extract(frame)
    assert features["rows"] == rows
    assert features["cols"] == cols
    assert features["dynamic_range_db"] > 0.0

    fusion = TemporalFusion(window_frames=2)
    weather_pred = fusion.update(WeatherRecognizer().predict(frame, features))
    bridge_pred = fusion.update(BridgeRecognizer().predict(frame, features))
    assert weather_pred.task == "weather"
    assert bridge_pred.task == "bridge"
    assert weather_pred.model_type == "heuristic_baseline"
    assert bridge_pred.model_type == "heuristic_deformation_baseline"

    result = RecognitionResult(
        frame_id=frame.frame_id,
        timestamp=frame.timestamp,
        channel_id=frame.channel_id,
        mode=frame.mode,
        features=features,
        predictions={
            "weather": weather_pred,
            "bridge": bridge_pred,
        },
    )

    temp_dir = Path(tempfile.mkdtemp(prefix="openisac_recognition_check_"))
    try:
        latest_path = temp_dir / "latest.json"
        jsonl_path = temp_dir / "predictions.jsonl"
        LatestJsonOutput(latest_path).write(result)
        JsonlOutput(jsonl_path).write(result)
        recorder = DatasetRecorder(temp_dir / "dataset")
        saved = recorder.save(frame, result)
        assert saved is not None and saved.exists()
        loaded = json.loads(latest_path.read_text(encoding="utf-8"))
        assert loaded["predictions"]["weather"]["task"] == "weather"
        assert loaded["predictions"]["bridge"]["task"] == "bridge"
        assert loaded["predictions"]["weather"]["model_type"] == "heuristic_baseline"
        assert loaded["predictions"]["bridge"]["model_type"] == "heuristic_deformation_baseline"
        _ = json.dumps(to_jsonable(result), ensure_ascii=False)
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

    print("recognition self-check passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
