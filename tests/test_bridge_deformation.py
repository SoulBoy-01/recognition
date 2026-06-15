from __future__ import annotations

from pathlib import Path
import sys
import unittest

import numpy as np

RECOGNITION_ROOT = Path(__file__).resolve().parents[1]
if str(RECOGNITION_ROOT) not in sys.path:
    sys.path.insert(0, str(RECOGNITION_ROOT))

from openisac_recognition.features import FeatureExtractor  # noqa: E402
from openisac_recognition.config import load_recognition_config  # noqa: E402
from openisac_recognition.tasks import BridgeRecognizer  # noqa: E402
from openisac_recognition.types import RecognitionFrame  # noqa: E402


def make_frame(frame_id: int, matrix: np.ndarray) -> RecognitionFrame:
    return RecognitionFrame(frame_id=frame_id, matrix=matrix.astype(np.complex64))


class BridgeDeformationTest(unittest.TestCase):
    def test_default_config_uses_deformation_thresholds(self) -> None:
        cfg = load_recognition_config(None)
        bridge_cfg = cfg["bridge"]

        self.assertIn("phase_drift_threshold_rad", bridge_cfg)
        self.assertIn("range_profile_change_threshold", bridge_cfg)
        self.assertNotIn("static_energy_threshold", bridge_cfg)
        self.assertNotIn("strong_scatterer_db", bridge_cfg)

    def test_feature_extractor_exposes_deformation_motion_features(self) -> None:
        base = np.ones((8, 16), dtype=np.complex64)
        shifted = base * np.exp(1j * 0.75)

        extractor = FeatureExtractor({"history_frames": 4})
        first = extractor.extract(make_frame(1, base))
        second = extractor.extract(make_frame(2, shifted))

        self.assertIn("phase_delta_mean_abs_rad", second)
        self.assertIn("range_profile_change", second)
        self.assertIn("low_doppler_energy_rolling_std", second)
        self.assertEqual(first["phase_delta_mean_abs_rad"], 0.0)
        self.assertGreater(second["phase_delta_mean_abs_rad"], 0.7)

    def test_bridge_recognizer_reports_deformation_anomaly_not_bridge_presence(self) -> None:
        recognizer = BridgeRecognizer({
            "possible_threshold": 0.30,
            "anomaly_threshold": 0.55,
            "phase_drift_threshold_rad": 0.20,
            "range_profile_change_threshold": 0.20,
            "vibration_energy_threshold": 0.10,
            "power_instability_threshold_db": 0.50,
        })
        frame = make_frame(10, np.ones((8, 16), dtype=np.complex64))
        prediction = recognizer.predict(
            frame,
            {
                "phase_delta_mean_abs_rad": 0.75,
                "range_profile_change": 0.35,
                "micro_doppler_energy": 0.20,
                "mean_power_db_rolling_std": 1.20,
                "low_doppler_energy_rolling_std": 0.08,
            },
        )

        self.assertEqual(prediction.task, "bridge")
        self.assertEqual(prediction.label, "deformation_anomaly")
        self.assertEqual(prediction.model_type, "heuristic_deformation_baseline")
        self.assertIn("deformation_score", prediction.details)
        self.assertIn("phase_drift_rad", prediction.details)
        self.assertNotIn("present", prediction.details)

    def test_bridge_recognizer_reports_normal_for_stable_baseline(self) -> None:
        recognizer = BridgeRecognizer()
        frame = make_frame(11, np.ones((8, 16), dtype=np.complex64))
        prediction = recognizer.predict(
            frame,
            {
                "phase_delta_mean_abs_rad": 0.01,
                "range_profile_change": 0.01,
                "micro_doppler_energy": 0.0,
                "mean_power_db_rolling_std": 0.02,
                "low_doppler_energy_rolling_std": 0.0,
            },
        )

        self.assertEqual(prediction.label, "normal")
        self.assertGreaterEqual(prediction.confidence, 0.5)


if __name__ == "__main__":
    unittest.main()
