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


K_RADAR_SOURCE_URL = "https://github.com/kaist-avelab/K-Radar"
K_RADAR_PAPER_URL = "https://arxiv.org/abs/2206.08171"
K_RADAR_LICENSE = "Dataset: CC BY-NC-ND; code: Apache 2.0"
K_RADAR_MATRIX_HINTS = [
    "radar_tensor",
    "tensor",
    "raed",
    "4d",
    "radar",
]
K_RADAR_VIEW_KEEP_AXES: dict[str, tuple[int, int]] = {
    "range_doppler": (0, 3),
    "range_azimuth": (0, 1),
    "range_elevation": (0, 2),
    "azimuth_doppler": (1, 3),
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert a small K-Radar RAED tensor sample to the local recognition session format."
    )
    parser.add_argument("--k-radar-root", type=Path, required=True)
    parser.add_argument("--matrix-dir", type=Path, default=None)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--session-name", required=True)
    parser.add_argument(
        "--view",
        choices=[*K_RADAR_VIEW_KEEP_AXES.keys(), "custom"],
        default="range_doppler",
    )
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
    parser.add_argument("--scene-type", default="road")
    parser.add_argument("--site", default="external_k_radar")
    parser.add_argument("--matrix-key", default="matrix")
    parser.add_argument(
        "--keep-axes",
        default="",
        help="Override view axes for 3D/4D tensor projection, e.g. 0,3 for RAED range-doppler.",
    )
    parser.add_argument("--reducer", choices=["max", "sum", "mean"], default="max")
    parser.add_argument("--max-frames", type=int, default=None)
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def discover_k_radar_matrix_dir(k_radar_root: str | Path, matrix_dir: str | Path | None = None) -> Path:
    if matrix_dir is not None:
        path = Path(matrix_dir)
        if not path.exists():
            raise FileNotFoundError(path)
        return path

    root = Path(k_radar_root)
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
        if any(hint in lower_name or hint in lower_path for hint in K_RADAR_MATRIX_HINTS):
            hinted_dirs.append(path)

    candidates = sorted(hinted_dirs or fallback_dirs)
    if not candidates:
        raise FileNotFoundError(f"No .npy/.npz K-Radar tensor directory found under {root}")
    return candidates[0]


def resolve_keep_axes(view: str, keep_axes: tuple[int, int] | None = None) -> tuple[int, int]:
    if keep_axes is not None:
        return keep_axes
    if view == "custom":
        raise ValueError("view='custom' requires explicit keep_axes")
    if view not in K_RADAR_VIEW_KEEP_AXES:
        raise ValueError(f"Unsupported K-Radar view: {view}")
    return K_RADAR_VIEW_KEEP_AXES[view]


def convert_k_radar_sample(
    k_radar_root: str | Path,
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
    scene_type: str = "road",
    site: str = "external_k_radar",
    matrix_key: str = "matrix",
    keep_axes: tuple[int, int] | None = None,
    reducer: str = "max",
    max_frames: int | None = None,
    overwrite: bool = False,
) -> Path:
    selected_matrix_dir = discover_k_radar_matrix_dir(k_radar_root, matrix_dir)
    selected_keep_axes = resolve_keep_axes(view, keep_axes)
    session_dir = convert_matrix_directory(
        input_dir=selected_matrix_dir,
        output_dir=output_dir,
        dataset_name="k_radar",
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
        source_url=K_RADAR_SOURCE_URL,
        license_text=K_RADAR_LICENSE,
        matrix_key=matrix_key,
        keep_axes=selected_keep_axes,
        reducer=reducer,
        max_frames=max_frames,
        overwrite=overwrite,
    )
    metadata_path = session_dir / "source_metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    metadata.update(
        {
            "source_dataset": "k_radar",
            "source_tensor": "RAED",
            "paper_url": K_RADAR_PAPER_URL,
            "k_radar_root": str(Path(k_radar_root)),
            "k_radar_matrix_dir": str(selected_matrix_dir),
            "k_radar_view": view,
            "axis_assumption": "RAED=(range, azimuth, elevation, doppler)",
            "projection": {
                "view": view,
                "keep_axes": list(selected_keep_axes),
                "reducer": reducer,
            },
            "conversion_note": (
                "Small K-Radar RAED tensor sample projected to 2D for local adapter "
                "validation only."
            ),
        }
    )
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return session_dir


def main() -> int:
    args = parse_args()
    session_dir = convert_k_radar_sample(
        k_radar_root=args.k_radar_root,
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
    print(f"converted K-Radar sample to {session_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
