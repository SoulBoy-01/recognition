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

from openisac_recognition.models.classical import ClassicalModelRecognizer, normalize_model_label  # noqa: E402
from openisac_recognition.types import RecognitionFrame, to_jsonable  # noqa: E402


class FakeEstimator:
    classes_ = np.asarray(["deformation_anomaly", "normal"])

    def predict(self, x: np.ndarray) -> np.ndarray:
        return np.asarray(["deformation_anomaly" if x[0, 0] >= 0.5 else "normal"])

    def predict_proba(self, x: np.ndarray) -> np.ndarray:
        if x[0, 0] >= 0.5:
            return np.asarray([[0.9, 0.1]])
        return np.asarray([[0.2, 0.8]])


class ClassicalModelRecognizerTest(unittest.TestCase):
    def test_predicts_with_artifact_feature_order_and_json_model_type(self) -> None:
        frame = RecognitionFrame(
            frame_id=1,
            matrix=np.zeros((2, 2), dtype=np.complex64),
        )
        artifact = {
            "task": "bridge",
            "model": "random_forest",
            "feature_names": ["phase_delta_mean_abs_rad", "cfar_density"],
            "labels": ["deformation_anomaly", "normal"],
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
                    "phase_delta_mean_abs_rad": 0.7,
                },
            )

        self.assertEqual(prediction.task, "bridge")
        self.assertEqual(prediction.label, "deformation_anomaly")
        self.assertEqual(prediction.model_type, "classical:random_forest")
        self.assertAlmostEqual(prediction.confidence, 0.9)
        self.assertEqual(
            prediction.details["raw_model_label"],
            "deformation_anomaly",
        )
        self.assertEqual(
            prediction.details["feature_names"],
            ["phase_delta_mean_abs_rad", "cfar_density"],
        )
        self.assertEqual(
            to_jsonable(prediction)["model_type"],
            "classical:random_forest",
        )

    def test_legacy_bridge_presence_labels_do_not_become_deformation_labels(self) -> None:
        self.assertEqual(normalize_model_label("bridge", "bridge_present"), "unknown")
        self.assertEqual(normalize_model_label("bridge", "bridge_absent"), "unknown")


if __name__ == "__main__":
    unittest.main()
