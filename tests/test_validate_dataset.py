from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

RECOGNITION_ROOT = Path(__file__).resolve().parents[1]
if str(RECOGNITION_ROOT) not in sys.path:
    sys.path.insert(0, str(RECOGNITION_ROOT))

from tools.validate_dataset import validate_session  # noqa: E402


class ValidateDatasetTest(unittest.TestCase):
    def test_valid_session_passes_and_writes_summary(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            session_dir = Path(temp_dir) / "weather_clear_siteA_001"
            make_session(session_dir)
            result = validate_session(session_dir, check_npz=True)

        self.assertTrue(result.ok)
        self.assertEqual(result.frame_count, 1)
        self.assertEqual(result.weather_label, "clear")
        self.assertEqual(result.bridge_present, "true")
        self.assertEqual(result.bridge_deformation_label, "normal")
        self.assertEqual(result.errors, [])

    def test_missing_frame_file_is_error(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            session_dir = Path(temp_dir) / "weather_clear_siteA_001"
            make_session(session_dir)
            (session_dir / "frames" / "frame_0000000001_ch0.npz").unlink()
            result = validate_session(session_dir, check_npz=True)

        self.assertFalse(result.ok)
        self.assertIn("missing frame file", "\n".join(result.errors))


def make_session(session_dir: Path) -> None:
    frames_dir = session_dir / "frames"
    frames_dir.mkdir(parents=True)
    labels = {
        "weather_label": "clear",
        "weather_source": "manual",
        "bridge_present": "true",
        "bridge_deformation_label": "normal",
        "deformation_reference": "baseline",
        "displacement_mm": 0.0,
        "vibration_label": "stable",
        "scene_type": "bridge",
        "site": "siteA",
        "distance_m": 30.0,
        "view_angle": "front",
        "antenna_note": "fixed roadside observation",
        "operator_note": "",
    }
    (session_dir / "labels.json").write_text(
        json.dumps(labels, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    np.savez_compressed(
        frames_dir / "frame_0000000001_ch0.npz",
        matrix=np.zeros((2, 2), dtype=np.complex64),
        frame_id=np.asarray([1], dtype=np.int64),
        channel_id=np.asarray([0], dtype=np.int32),
    )
    manifest_row = {
        "frame_path": "frames/frame_0000000001_ch0.npz",
        "frame_id": 1,
        "channel_id": 0,
        "mode": "mono",
        "timestamp": "2026-06-09T00:00:00+00:00",
        "runtime_params": {},
        "metadata": {},
        "result": None,
    }
    (session_dir / "manifest.jsonl").write_text(
        json.dumps(manifest_row, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    unittest.main()
