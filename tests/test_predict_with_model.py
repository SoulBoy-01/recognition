from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

import joblib
import numpy as np

RECOGNITION_ROOT = Path(__file__).resolve().parents[1]
if str(RECOGNITION_ROOT) not in sys.path:
    sys.path.insert(0, str(RECOGNITION_ROOT))

from tools.predict_with_model import run_prediction_file  # noqa: E402


class WeatherEstimator:
    classes_ = np.asarray(["clear", "precipitation_or_clutter"])

    def predict(self, x: np.ndarray) -> np.ndarray:
        return np.asarray(["precipitation_or_clutter" if x[0, 0] >= 0.5 else "clear"])

    def predict_proba(self, x: np.ndarray) -> np.ndarray:
        if x[0, 0] >= 0.5:
            return np.asarray([[0.2, 0.8]])
        return np.asarray([[0.75, 0.25]])


class PredictWithModelTest(unittest.TestCase):
    def test_writes_jsonl_predictions_from_feature_csv(self) -> None:
        artifact = {
            "task": "weather",
            "model": "random_forest",
            "feature_names": ["cfar_density"],
            "labels": ["clear", "precipitation_or_clutter"],
            "estimator": WeatherEstimator(),
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            features_path = root / "features.csv"
            model_path = root / "weather_rf.joblib"
            output_path = root / "predictions.jsonl"
            features_path.write_text(
                "frame_id,cfar_density\n1,0.7\n",
                encoding="utf-8",
            )
            joblib.dump(artifact, model_path)

            count = run_prediction_file(features_path, model_path, output_path)

            rows = [
                json.loads(line)
                for line in output_path.read_text(encoding="utf-8").splitlines()
            ]

        self.assertEqual(count, 1)
        self.assertEqual(rows[0]["frame_id"], 1)
        self.assertEqual(rows[0]["prediction"]["task"], "weather")
        self.assertEqual(rows[0]["prediction"]["label"], "precipitation_or_clutter")
        self.assertEqual(rows[0]["prediction"]["model_type"], "classical:random_forest")


if __name__ == "__main__":
    unittest.main()
