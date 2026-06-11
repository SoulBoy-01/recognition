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

from tools.external_adapters.convert_carrada_sample import convert_carrada_sample  # noqa: E402
from tools.validate_dataset import validate_session  # noqa: E402


class CarradaAdapterTest(unittest.TestCase):
    def test_converts_carrada_like_range_doppler_sample(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            carrada_root = root / "Carrada"
            matrix_dir = carrada_root / "range_doppler_numpy"
            output_dir = root / "converted"
            matrix_dir.mkdir(parents=True)
            np.save(matrix_dir / "000000.npy", np.ones((8, 16), dtype=np.float32))
            np.save(matrix_dir / "000001.npy", np.ones((8, 16), dtype=np.float32) * 2)

            session_dir = convert_carrada_sample(
                carrada_root=carrada_root,
                output_dir=output_dir,
                session_name="carrada_rd_sample_001",
                matrix_dir=matrix_dir,
                view="range_doppler",
                max_frames=2,
                overwrite=True,
            )
            result = validate_session(session_dir)
            metadata = json.loads((session_dir / "source_metadata.json").read_text(encoding="utf-8"))

        self.assertTrue(result.ok)
        self.assertEqual(result.frame_count, 2)
        self.assertEqual(metadata["source_dataset"], "carrada")
        self.assertEqual(metadata["carrada_view"], "range_doppler")
        self.assertIn("CC BY-NC-SA 4.0", metadata["license"])


if __name__ == "__main__":
    unittest.main()
