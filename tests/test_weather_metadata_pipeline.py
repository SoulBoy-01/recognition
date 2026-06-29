from __future__ import annotations

import csv
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest

RECOGNITION_ROOT = Path(__file__).resolve().parents[1]
if str(RECOGNITION_ROOT) not in sys.path:
    sys.path.insert(0, str(RECOGNITION_ROOT))

from tools.analyze_weather_feature_baseline import analyze_features, write_csv_summary, write_markdown_summary  # noqa: E402
from tools.export_features import export_session, write_csv  # noqa: E402
from tools.record_sensing_dataset import build_session_labels  # noqa: E402
from tools.validate_dataset import SessionValidationResult, validate_session, write_report  # noqa: E402


class WeatherMetadataPipelineTest(unittest.TestCase):
    def test_record_labels_include_weather_environment_metadata(self) -> None:
        args = types.SimpleNamespace(
            weather_label="clear",
            weather_source="manual",
            bridge_present="unknown",
            scene_type="unknown",
            site="siteA",
            distance_m=30.0,
            view_angle="front",
            antenna_note="fixed",
            operator_note="office clear baseline",
            environment_type="indoor",
            room_type="office",
            weather_exposure="indoor_only",
            people_motion="occasional",
            computer_density="high",
            tx_rx_distance_m=4.5,
            antenna_height_m=1.2,
            antenna_direction="toward_window",
            window_state="closed",
            collection_goal="weather",
            session_quality="usable",
            negative_scene_note="",
        )

        labels = build_session_labels(args)

        self.assertEqual(labels["environment_type"], "indoor")
        self.assertEqual(labels["room_type"], "office")
        self.assertEqual(labels["weather_exposure"], "indoor_only")
        self.assertEqual(labels["computer_density"], "high")
        self.assertEqual(labels["tx_rx_distance_m"], 4.5)
        self.assertEqual(labels["antenna_height_m"], 1.2)

    def test_validate_rejects_invalid_weather_environment_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            session_dir = make_session(Path(temp_dir), "weather_clear_indoor_office_siteA_001")
            labels_path = session_dir / "labels.json"
            labels = json.loads(labels_path.read_text(encoding="utf-8"))
            labels["environment_type"] = "inside-ish"
            labels["weather_exposure"] = "windowmaybe"
            labels_path.write_text(json.dumps(labels, ensure_ascii=False), encoding="utf-8")

            result = validate_session(session_dir, check_npz=False)

        self.assertFalse(result.ok)
        self.assertIn("invalid environment_type", "\n".join(result.errors))
        self.assertIn("invalid weather_exposure", "\n".join(result.errors))

    def test_export_features_preserves_session_environment_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            session_dir = make_session(root, "weather_clear_indoor_office_siteA_001")
            output = root / "features.csv"

            rows = export_session(session_dir, extractor=None)
            write_csv(output, rows)
            exported = list(csv.DictReader(output.open("r", encoding="utf-8-sig", newline="")))

        self.assertEqual(exported[0]["environment_type"], "indoor")
        self.assertEqual(exported[0]["room_type"], "office")
        self.assertEqual(exported[0]["weather_exposure"], "indoor_only")
        self.assertEqual(exported[0]["computer_density"], "high")

    def test_analyze_weather_feature_baseline_groups_by_session_and_environment(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            features = root / "features.csv"
            features.write_text(
                "\n".join(
                    [
                        "session,weather_label,environment_type,weather_exposure,mean_power_db,rd_entropy,cfar_density",
                        "indoor_001,clear,indoor,indoor_only,10,0.10,0.001",
                        "indoor_001,clear,indoor,indoor_only,14,0.30,0.003",
                        "outdoor_001,precipitation_or_clutter,outdoor,direct_outdoor,20,0.70,0.020",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            md_path = root / "summary.md"
            csv_path = root / "summary.csv"

            summary = analyze_features(
                features,
                group_by=["session", "weather_label", "environment_type", "weather_exposure"],
            )
            write_markdown_summary(md_path, summary)
            write_csv_summary(csv_path, summary)
            md_text = md_path.read_text(encoding="utf-8")
            rows = list(csv.DictReader(csv_path.open("r", encoding="utf-8-sig", newline="")))

        self.assertEqual(len(summary.rows), 2)
        self.assertIn("weather_feature_baseline", md_text)
        self.assertEqual(rows[0]["session"], "indoor_001")
        self.assertEqual(rows[0]["mean_power_db_mean"], "12.000000")
        self.assertEqual(rows[1]["environment_type"], "outdoor")

    def test_markdown_reports_use_readable_chinese_text(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            validation_report = root / "validation.md"
            baseline_report = root / "baseline.md"
            summary = analyze_features(
                make_feature_csv(root),
                group_by=["session", "weather_label", "environment_type", "weather_exposure"],
            )

            write_report(
                validation_report,
                [
                    SessionValidationResult(
                        session_dir=root / "weather_clear_indoor_office_siteA_001",
                        ok=True,
                        frame_count=64,
                        weather_label="clear",
                        bridge_present="unknown",
                        scene_type="office",
                    )
                ],
            )
            write_markdown_summary(baseline_report, summary)

            validation_text = validation_report.read_text(encoding="utf-8")
            baseline_text = baseline_report.read_text(encoding="utf-8")

        self.assertIn("ISAC 识别数据集校验报告", validation_text)
        self.assertIn("Session 明细", validation_text)
        self.assertIn("天气特征基线分析报告", baseline_text)
        self.assertIn("解读提示", baseline_text)


def make_session(root: Path, session_name: str) -> Path:
    session_dir = root / session_name
    frames_dir = session_dir / "frames"
    frames_dir.mkdir(parents=True)
    labels = {
        "weather_label": "clear",
        "weather_source": "manual",
        "bridge_present": "unknown",
        "scene_type": "unknown",
        "site": "siteA",
        "distance_m": 30.0,
        "view_angle": "front",
        "antenna_note": "fixed",
        "operator_note": "office clear baseline",
        "environment_type": "indoor",
        "room_type": "office",
        "weather_exposure": "indoor_only",
        "people_motion": "occasional",
        "computer_density": "high",
        "tx_rx_distance_m": 4.5,
        "antenna_height_m": 1.2,
        "antenna_direction": "toward_window",
        "window_state": "closed",
        "collection_goal": "weather",
        "session_quality": "usable",
        "negative_scene_note": "",
    }
    (session_dir / "labels.json").write_text(
        json.dumps(labels, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    manifest_row = {
        "frame_path": "frames/frame_0000000001_ch0.npz",
        "frame_id": 1,
        "channel_id": 0,
        "mode": "mono",
        "timestamp": "2026-06-18T00:00:00+00:00",
        "runtime_params": {},
        "metadata": {},
        "result": {
            "features": {
                "mean_power_db": 10.0,
                "rd_entropy": 0.1,
                "cfar_density": 0.001,
            }
        },
    }
    (session_dir / "manifest.jsonl").write_text(
        json.dumps(manifest_row, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return session_dir


def make_feature_csv(root: Path) -> Path:
    features = root / "features.csv"
    features.write_text(
        "\n".join(
            [
                "session,weather_label,environment_type,weather_exposure,mean_power_db,rd_entropy,cfar_density",
                "indoor_001,clear,indoor,indoor_only,10,0.10,0.001",
                "indoor_001,clear,indoor,indoor_only,14,0.30,0.003",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return features


if __name__ == "__main__":
    unittest.main()
