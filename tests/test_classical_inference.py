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

from openisac_recognition.models.classical import ClassicalModelRecognizer  # noqa: E402
from openisac_recognition.types import RecognitionFrame, to_jsonable  # noqa: E402


class FakeEstimator:
    classes_ = np.asarray(["bridge_absent", "bridge_present"])

    def predict(self, x: np.ndarray) -> np.ndarray:
        return np.asarray(["bridge_present" if x[0, 0] >= 0.5 else "bridge_absent"])

    def predict_proba(self, x: np.ndarray) -> np.ndarray:
        if x[0, 0] >= 0.5:
            return np.asarray([[0.1, 0.9]])
        return np.asarray([[0.8, 0.2]])


class ClassicalModelRecognizerTest(unittest.TestCase):
    def test_predicts_with_artifact_feature_order_and_json_model_type(self) -> None:
        frame = RecognitionFrame(
            frame_id=1,
            matrix=np.zeros((2, 2), dtype=np.complex64),
        )
        artifact = {
            "task": "bridge",
            "model": "random_forest",
            "feature_names": ["low_doppler_energy_fraction", "cfar_density"],
            "labels": ["bridge_absent", "bridge_present"],
            "estimator": FakeEstimator(),
        }

        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "bridge_rf.joblib"
            joblib.dump(artifact, path)

            recognizer = ClassicalModelRecognizer.from_artifact(path)
            prediction = recognizer.predict(
                frame,
                {
                    "cfar_density": 0.0,
                    "low_doppler_energy_fraction": 0.7,
                },
            )

        self.assertEqual(prediction.task, "bridge")
        self.assertEqual(prediction.label, "bridge_like_static_structure")
        self.assertEqual(prediction.model_type, "classical:random_forest")
        self.assertAlmostEqual(prediction.confidence, 0.9)
        self.assertEqual(
            prediction.details["raw_model_label"],
            "bridge_present",
        )
        self.assertEqual(
            prediction.details["feature_names"],
            ["low_doppler_energy_fraction", "cfar_density"],
        )
        self.assertEqual(
            to_jsonable(prediction)["model_type"],
            "classical:random_forest",
        )


if __name__ == "__main__":
    unittest.main()
