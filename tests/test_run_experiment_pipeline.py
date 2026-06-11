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

from tools.run_experiment_pipeline import run_experiment_pipeline  # noqa: E402


class RunExperimentPipelineTest(unittest.TestCase):
    def test_runs_trainable_bridge_experiment_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            dataset_dir = root / "dataset"
            make_session(dataset_dir, "bridge_present_001", "true", [0.9, 0.8])
            make_session(dataset_dir, "bridge_absent_001", "false", [0.1, 0.2])

            result = run_experiment_pipeline(
                dataset_dir=dataset_dir,
                task="bridge",
                experiment_name="unit_bridge",
                output_root=root / "reports",
                model_name="random_forest",
                test_size=0.5,
                seed=7,
                overwrite=True,
            )

            experiment_dir = root / "reports" / "unit_bridge"
            summary = (experiment_dir / "summary.md").read_text(encoding="utf-8")
            self.assertEqual(result.status, "completed")
            self.assertTrue((experiment_dir / "validation.md").exists())
            self.assertTrue((experiment_dir / "features.csv").exists())
            self.assertTrue((experiment_dir / "model.joblib").exists())
            self.assertTrue((experiment_dir / "train_report.md").exists())
            self.assertTrue((experiment_dir / "eval_report.md").exists())
            self.assertTrue((experiment_dir / "baseline_vs_model.md").exists())
            self.assertIn("实验状态", summary)
            self.assertIn("completed", summary)

    def test_exports_unlabeled_dataset_and_skips_training(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            dataset_dir = root / "dataset"
            make_session(dataset_dir, "unknown_001", "unknown", [0.4])

            result = run_experiment_pipeline(
                dataset_dir=dataset_dir,
                task="bridge",
                experiment_name="unit_unknown",
                output_root=root / "reports",
                model_name="random_forest",
                overwrite=True,
            )

            experiment_dir = root / "reports" / "unit_unknown"
            summary = (experiment_dir / "summary.md").read_text(encoding="utf-8")
            self.assertEqual(result.status, "skipped_training")
            self.assertTrue((experiment_dir / "validation.md").exists())
            self.assertTrue((experiment_dir / "features.csv").exists())
            self.assertFalse((experiment_dir / "model.joblib").exists())
            self.assertIn("训练已跳过", summary)


def make_session(dataset_dir: Path, session_name: str, bridge_present: str, values: list[float]) -> None:
    session_dir = dataset_dir / "sessions" / session_name
    frames_dir = session_dir / "frames"
    frames_dir.mkdir(parents=True)
    labels = {
        "weather_label": "clear" if bridge_present != "unknown" else "unknown",
        "weather_source": "synthetic",
        "bridge_present": bridge_present,
        "scene_type": "bridge" if bridge_present == "true" else "road",
        "site": "unit_test",
    }
    (session_dir / "labels.json").write_text(
        json.dumps(labels, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    rows = []
    for index, value in enumerate(values):
        frame_name = f"frame_{index:010d}_ch0.npz"
        np.savez_compressed(
            frames_dir / frame_name,
            matrix=np.ones((4, 4), dtype=np.float32) * value,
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
                "runtime_params": {},
                "metadata": {},
                "result": {
                    "features": {
                        "low_doppler_energy_fraction": value,
                        "target_cluster_count": 2.0 if bridge_present == "true" else 0.0,
                        "dynamic_range_db": 30.0 if bridge_present == "true" else 5.0,
                        "high_power_density": value,
                    }
                },
            }
        )
    (session_dir / "manifest.jsonl").write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    unittest.main()
