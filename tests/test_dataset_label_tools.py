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

from tools.check_label_balance import check_label_balance  # noqa: E402
from tools.summarize_dataset_labels import summarize_dataset_labels, write_markdown_report  # noqa: E402


class DatasetLabelToolsTest(unittest.TestCase):
    def test_summarizes_session_frame_and_label_counts(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            dataset_dir = Path(temp_dir) / "dataset"
            make_session(dataset_dir, "weather_clear_001", "clear", "false", "unknown", "open_area", 2)
            make_session(dataset_dir, "weather_rain_001", "heavy_rain", "false", "unknown", "road", 3)
            make_session(dataset_dir, "bridge_normal_001", "clear", "true", "normal", "bridge", 4)
            make_session(dataset_dir, "bridge_anomaly_001", "clear", "true", "deformation_anomaly", "bridge", 5)
            make_session(dataset_dir, "unknown_001", "unknown", "unknown", "unknown", "unknown", 1)
            report_path = Path(temp_dir) / "summary.md"

            summary = summarize_dataset_labels(dataset_dir)
            write_markdown_report(report_path, summary)
            report_text = report_path.read_text(encoding="utf-8")

        self.assertEqual(summary.session_count, 5)
        self.assertEqual(summary.frame_count, 15)
        self.assertEqual(summary.weather_labels["clear"].sessions, 3)
        self.assertEqual(summary.weather_labels["heavy_rain"].frames, 3)
        self.assertEqual(summary.bridge_present["true"].sessions, 2)
        self.assertEqual(summary.bridge_deformation_labels["normal"].sessions, 1)
        self.assertEqual(summary.bridge_deformation_labels["deformation_anomaly"].frames, 5)
        self.assertEqual(summary.scene_types["bridge"].frames, 9)
        self.assertIn("数据集标签统计报告", report_text)
        self.assertIn("weather_clear_001", report_text)

    def test_checks_bridge_balance_and_reports_weather_gap(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            dataset_dir = Path(temp_dir) / "dataset"
            make_session(dataset_dir, "bridge_normal_001", "clear", "true", "normal", "bridge", 4)
            make_session(dataset_dir, "bridge_anomaly_001", "clear", "true", "deformation_anomaly", "bridge", 4)
            make_session(dataset_dir, "unknown_001", "unknown", "unknown", "unknown", "unknown", 1)

            bridge_result = check_label_balance(
                dataset_dir,
                task="bridge",
                min_classes=2,
                min_sessions_per_class=1,
                min_frames_per_class=1,
            )
            weather_result = check_label_balance(
                dataset_dir,
                task="weather",
                min_classes=2,
                min_sessions_per_class=1,
                min_frames_per_class=1,
            )

        self.assertTrue(bridge_result.ok)
        self.assertFalse(weather_result.ok)
        self.assertIn("有效类别数不足", "\n".join(weather_result.issues))


def make_session(
    dataset_dir: Path,
    session_name: str,
    weather_label: str,
    bridge_present: str,
    bridge_deformation_label: str,
    scene_type: str,
    frame_count: int,
) -> None:
    session_dir = dataset_dir / "sessions" / session_name
    frames_dir = session_dir / "frames"
    frames_dir.mkdir(parents=True)
    labels = {
        "weather_label": weather_label,
        "weather_source": "synthetic",
        "bridge_present": bridge_present,
        "bridge_deformation_label": bridge_deformation_label,
        "deformation_reference": "baseline" if bridge_deformation_label == "normal" else "changed",
        "displacement_mm": 0.0 if bridge_deformation_label == "normal" else 12.0,
        "vibration_label": "stable" if bridge_deformation_label == "normal" else "abnormal",
        "scene_type": scene_type,
        "site": "unit_test",
    }
    (session_dir / "labels.json").write_text(
        json.dumps(labels, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    rows = []
    for index in range(frame_count):
        frame_name = f"frame_{index:010d}_ch0.npz"
        np.savez_compressed(
            frames_dir / frame_name,
            matrix=np.ones((2, 2), dtype=np.float32),
            frame_id=np.asarray([index], dtype=np.int64),
            channel_id=np.asarray([0], dtype=np.int32),
        )
        rows.append(
            {
                "frame_path": f"frames/{frame_name}",
                "frame_id": index,
                "channel_id": 0,
                "mode": "external",
                "timestamp": "",
            }
        )
    (session_dir / "manifest.jsonl").write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    unittest.main()
