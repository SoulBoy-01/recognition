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

from tools.external_adapters.convert_k_radar_sample import convert_k_radar_sample  # noqa: E402
from tools.validate_dataset import validate_session  # noqa: E402


class KRadarAdapterTest(unittest.TestCase):
    def test_converts_raed_tensor_to_range_doppler_session(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            k_radar_root = root / "K-Radar"
            tensor_dir = k_radar_root / "radar_tensor"
            output_dir = root / "converted"
            tensor_dir.mkdir(parents=True)
            tensor = np.arange(2 * 3 * 4 * 5, dtype=np.float32).reshape(2, 3, 4, 5)
            np.save(tensor_dir / "000000.npy", tensor)

            session_dir = convert_k_radar_sample(
                k_radar_root=k_radar_root,
                output_dir=output_dir,
                session_name="k_radar_fog_sample_001",
                view="range_doppler",
                weather_label="fog",
                max_frames=1,
                overwrite=True,
            )
            result = validate_session(session_dir)
            metadata = json.loads((session_dir / "source_metadata.json").read_text(encoding="utf-8"))
            with np.load(session_dir / "frames" / "frame_0000000000_ch0.npz", allow_pickle=False) as data:
                matrix = np.asarray(data["matrix"])

        self.assertTrue(result.ok)
        self.assertEqual(result.frame_count, 1)
        self.assertEqual(matrix.shape, (2, 5))
        np.testing.assert_allclose(matrix, tensor.max(axis=(1, 2)))
        self.assertEqual(metadata["source_dataset"], "k_radar")
        self.assertEqual(metadata["source_tensor"], "RAED")
        self.assertEqual(metadata["k_radar_view"], "range_doppler")
        self.assertEqual(metadata["axis_assumption"], "RAED=(range, azimuth, elevation, doppler)")
        self.assertIn("CC BY-NC-ND", metadata["license"])


if __name__ == "__main__":
    unittest.main()
