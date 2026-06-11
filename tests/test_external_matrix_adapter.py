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

from tools.external_adapters.convert_matrix_directory import convert_matrix_directory  # noqa: E402
from tools.validate_dataset import validate_session  # noqa: E402


class ExternalMatrixAdapterTest(unittest.TestCase):
    def test_converts_2d_matrix_directory_to_valid_session(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            input_dir = root / "raw"
            output_dir = root / "converted"
            input_dir.mkdir()
            np.save(input_dir / "frame_a.npy", np.ones((4, 5), dtype=np.float32))
            np.savez(input_dir / "frame_b.npz", matrix=np.ones((4, 5), dtype=np.float32) * 2)

            session_dir = convert_matrix_directory(
                input_dir=input_dir,
                output_dir=output_dir,
                dataset_name="unit_external",
                session_name="unit_session",
                weather_label="clear",
                bridge_present="false",
                scene_type="road",
                site="external_unit",
            )

            result = validate_session(session_dir)
            manifest = [
                json.loads(line)
                for line in (session_dir / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
            ]

        self.assertTrue(result.ok)
        self.assertEqual(result.frame_count, 2)
        self.assertEqual(manifest[0]["mode"], "external")
        self.assertEqual(manifest[0]["runtime_params"]["external_dataset"], "unit_external")

    def test_projects_4d_tensor_to_2d_matrix(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            input_dir = root / "raw"
            output_dir = root / "converted"
            input_dir.mkdir()
            tensor = np.arange(2 * 3 * 4 * 5, dtype=np.float32).reshape(2, 3, 4, 5)
            np.save(input_dir / "tensor.npy", tensor)

            session_dir = convert_matrix_directory(
                input_dir=input_dir,
                output_dir=output_dir,
                dataset_name="k_radar_sample",
                session_name="projected_session",
                weather_label="fog",
                bridge_present="unknown",
                scene_type="road",
                site="external_unit",
                keep_axes=(2, 3),
                reducer="max",
            )

            frame_path = session_dir / "frames" / "frame_0000000000_ch0.npz"
            with np.load(frame_path, allow_pickle=False) as data:
                matrix = np.asarray(data["matrix"])

        self.assertEqual(matrix.shape, (4, 5))
        np.testing.assert_allclose(matrix, tensor.max(axis=(0, 1)))


if __name__ == "__main__":
    unittest.main()
