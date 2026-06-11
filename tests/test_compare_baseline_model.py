from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

import joblib
import numpy as np

RECOGNITION_ROOT = Path(__file__).resolve().parents[1]
if str(RECOGNITION_ROOT) not in sys.path:
    sys.path.insert(0, str(RECOGNITION_ROOT))

from tools.compare_baseline_model import compare_task  # noqa: E402


class BridgeEstimator:
    classes_ = np.asarray(["bridge_absent", "bridge_present"])

    def predict(self, x: np.ndarray) -> np.ndarray:
        return np.asarray(["bridge_present" if row[0] >= 0.5 else "bridge_absent" for row in x])

    def predict_proba(self, x: np.ndarray) -> np.ndarray:
        return np.asarray([
            [0.1, 0.9] if row[0] >= 0.5 else [0.8, 0.2]
            for row in x
        ])


class CompareBaselineModelTest(unittest.TestCase):
    def test_writes_chinese_markdown_report_for_baseline_and_model(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            features_path = root / "features.csv"
            model_path = root / "bridge_rf.joblib"
            report_path = root / "compare.md"
            features_path.write_text(
                "\n".join([
                    "frame_id,bridge_present,low_doppler_energy_fraction,target_cluster_count,dynamic_range_db,high_power_density",
                    "1,true,0.8,2,30,0.1",
                    "2,false,0.1,0,5,0",
                ]),
                encoding="utf-8",
            )
            joblib.dump(
                {
                    "task": "bridge",
                    "model": "random_forest",
                    "feature_names": ["low_doppler_energy_fraction"],
                    "labels": ["bridge_absent", "bridge_present"],
                    "estimator": BridgeEstimator(),
                },
                model_path,
            )

            result = compare_task("bridge", features_path, model_path, report_path)
            report = report_path.read_text(encoding="utf-8")

        self.assertEqual(result["task"], "bridge")
        self.assertEqual(result["sample_count"], 2)
        self.assertIn("# bridge baseline vs classical model 对比评估", report)
        self.assertIn("启发式 baseline", report)
        self.assertIn("classical:random_forest", report)
        self.assertIn("accuracy", report)
        self.assertIn("混淆矩阵", report)


if __name__ == "__main__":
    unittest.main()
