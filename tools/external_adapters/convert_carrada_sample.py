#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

RECOGNITION_ROOT = Path(__file__).resolve().parents[2]
if str(RECOGNITION_ROOT) not in sys.path:
    sys.path.insert(0, str(RECOGNITION_ROOT))

from tools.external_adapters.convert_matrix_directory import (  # noqa: E402
    convert_matrix_directory,
    parse_keep_axes,
)


CARRADA_SOURCE_URL = "https://github.com/valeoai/carrada_dataset"
CARRADA_DATASET_PAGE = "https://arthurouaknine.github.io/codeanddata/carrada"
CARRADA_LICENSE = "Dataset: CC BY-NC-SA 4.0; repository: GPL 3.0"
CARRADA_MATRIX_HINTS = [
    "range_doppler",
    "range-doppler",
    "range_angle",
    "range-angle",
    "rad",
    "rd",
    "ra",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert a small CARRADA matrix sample to the local recognition session format."
    )
    parser.add_argument("--carrada-root", type=Path, required=True)
    parser.add_argument("--matrix-dir", type=Path, default=None)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--session-name", required=True)
    parser.add_argument("--view", default="range_doppler")
    parser.add_argument("--weather-label", default="unknown")
    parser.add_argument("--bridge-present", choices=["unknown", "true", "false"], default="unknown")
    parser.add_argument(
        "--bridge-deformation-label",
        choices=["unknown", "normal", "possible_deformation", "deformation_anomaly"],
        default="unknown",
    )
    parser.add_argument("--deformation-reference", default="unknown")
    parser.add_argument("--displacement-mm", type=float, default=None)
    parser.add_argument("--vibration-label", choices=["unknown", "stable", "abnormal"], default="unknown")
    parser.add_argument("--scene-type", default="unknown")
    parser.add_argument("--site", default="external_carrada")
    parser.add_argument("--matrix-key", default="matrix")
    parser.add_argument("--keep-axes", default="")
    parser.add_argument("--reducer", choices=["max", "sum", "mean"], default="max")
    parser.add_argument("--max-frames", type=int, default=None)
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def discover_carrada_matrix_dir(carrada_root: str | Path, matrix_dir: str | Path | None = None) -> Path:
    if matrix_dir is not None:
        path = Path(matrix_dir)
        if not path.exists():
            raise FileNotFoundError(path)
        return path

    root = Path(carrada_root)
    if not root.exists():
        raise FileNotFoundError(root)

    hinted_dirs: list[Path] = []
    fallback_dirs: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_dir():
            continue
        has_matrix = any(path.glob("*.npy")) or any(path.glob("*.npz"))
        if not has_matrix:
            continue
        fallback_dirs.append(path)
        lower_name = path.name.lower()
        lower_path = str(path).lower()
        if any(hint in lower_name or hint in lower_path for hint in CARRADA_MATRIX_HINTS):
            hinted_dirs.append(path)

    candidates = sorted(hinted_dirs or fallback_dirs)
    if not candidates:
        raise FileNotFoundError(f"No .npy/.npz CARRADA matrix directory found under {root}")
    return candidates[0]


def convert_carrada_sample(
    carrada_root: str | Path,
    output_dir: str | Path,
    session_name: str,
    matrix_dir: str | Path | None = None,
    view: str = "range_doppler",
    weather_label: str = "unknown",
    bridge_present: str = "unknown",
    bridge_deformation_label: str = "unknown",
    deformation_reference: str = "unknown",
    displacement_mm: float | None = None,
    vibration_label: str = "unknown",
    scene_type: str = "unknown",
    site: str = "external_carrada",
    matrix_key: str = "matrix",
    keep_axes: tuple[int, int] | None = None,
    reducer: str = "max",
    max_frames: int | None = None,
    overwrite: bool = False,
) -> Path:
    selected_matrix_dir = discover_carrada_matrix_dir(carrada_root, matrix_dir)
    session_dir = convert_matrix_directory(
        input_dir=selected_matrix_dir,
        output_dir=output_dir,
        dataset_name="carrada",
        session_name=session_name,
        weather_label=weather_label,
        weather_source="external",
        bridge_present=bridge_present,
        bridge_deformation_label=bridge_deformation_label,
        deformation_reference=deformation_reference,
        displacement_mm=displacement_mm,
        vibration_label=vibration_label,
        scene_type=scene_type,
        site=site,
        source_url=CARRADA_SOURCE_URL,
        license_text=CARRADA_LICENSE,
        matrix_key=matrix_key,
        keep_axes=keep_axes,
        reducer=reducer,
        max_frames=max_frames,
        overwrite=overwrite,
    )
    metadata_path = session_dir / "source_metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    metadata.update(
        {
            "source_dataset": "carrada",
            "dataset_page": CARRADA_DATASET_PAGE,
            "carrada_root": str(Path(carrada_root)),
            "carrada_matrix_dir": str(selected_matrix_dir),
            "carrada_view": view,
            "conversion_note": "Small CARRADA matrix sample converted for local adapter validation only.",
        }
    )
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return session_dir


def main() -> int:
    args = parse_args()
    session_dir = convert_carrada_sample(
        carrada_root=args.carrada_root,
        output_dir=args.output_dir,
        session_name=args.session_name,
        matrix_dir=args.matrix_dir,
        view=args.view,
        weather_label=args.weather_label,
        bridge_present=args.bridge_present,
        bridge_deformation_label=args.bridge_deformation_label,
        deformation_reference=args.deformation_reference,
        displacement_mm=args.displacement_mm,
        vibration_label=args.vibration_label,
        scene_type=args.scene_type,
        site=args.site,
        matrix_key=args.matrix_key,
        keep_axes=parse_keep_axes(args.keep_axes),
        reducer=args.reducer,
        max_frames=args.max_frames,
        overwrite=args.overwrite,
    )
    print(f"converted CARRADA sample to {session_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
