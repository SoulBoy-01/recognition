#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import sys
from typing import Any

import numpy as np

RECOGNITION_ROOT = Path(__file__).resolve().parents[2]
if str(RECOGNITION_ROOT) not in sys.path:
    sys.path.insert(0, str(RECOGNITION_ROOT))

from tools.external_adapters.common import (  # noqa: E402
    append_jsonl,
    discover_matrix_files,
    load_matrix_file,
    project_to_2d,
    write_json,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert a directory of external .npy/.npz radar matrices to recognition session format."
    )
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--dataset-name", required=True)
    parser.add_argument("--session-name", required=True)
    parser.add_argument("--weather-label", default="unknown")
    parser.add_argument("--weather-source", default="external")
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
    parser.add_argument("--site", default="external")
    parser.add_argument("--source-url", default="")
    parser.add_argument("--license", default="")
    parser.add_argument("--matrix-key", default="matrix")
    parser.add_argument("--keep-axes", default="", help="Two axes to keep for 3D/4D tensor projection, e.g. 2,3.")
    parser.add_argument("--reducer", choices=["max", "sum", "mean"], default="max")
    parser.add_argument("--max-frames", type=int, default=None)
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def parse_keep_axes(value: str) -> tuple[int, int] | None:
    text = value.strip()
    if not text:
        return None
    parts = [item.strip() for item in text.split(",")]
    if len(parts) != 2:
        raise ValueError("--keep-axes must contain two comma-separated integers, e.g. 2,3")
    return int(parts[0]), int(parts[1])


def convert_matrix_directory(
    input_dir: str | Path,
    output_dir: str | Path,
    dataset_name: str,
    session_name: str,
    weather_label: str = "unknown",
    weather_source: str = "external",
    bridge_present: str = "unknown",
    bridge_deformation_label: str = "unknown",
    deformation_reference: str = "unknown",
    displacement_mm: float | None = None,
    vibration_label: str = "unknown",
    scene_type: str = "unknown",
    site: str = "external",
    source_url: str = "",
    license_text: str = "",
    matrix_key: str = "matrix",
    keep_axes: tuple[int, int] | None = None,
    reducer: str = "max",
    max_frames: int | None = None,
    overwrite: bool = False,
) -> Path:
    source_files = discover_matrix_files(input_dir)
    if max_frames is not None:
        source_files = source_files[: max(0, int(max_frames))]
    if not source_files:
        raise FileNotFoundError(f"No .npy/.npz matrix files found under {input_dir}")

    session_dir = Path(output_dir) / "sessions" / session_name
    if session_dir.exists() and overwrite:
        shutil.rmtree(session_dir)
    session_dir.mkdir(parents=True, exist_ok=True)
    frames_dir = session_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    write_json(
        session_dir / "labels.json",
        {
            "weather_label": weather_label,
            "weather_source": weather_source,
            "bridge_present": bridge_present,
            "bridge_deformation_label": bridge_deformation_label,
            "deformation_reference": deformation_reference,
            "displacement_mm": displacement_mm,
            "vibration_label": vibration_label,
            "scene_type": scene_type,
            "site": site,
            "distance_m": None,
            "view_angle": "external",
            "antenna_note": f"external dataset: {dataset_name}",
            "operator_note": "Converted external public dataset sample; not local ISAC sensing data.",
        },
    )
    write_json(
        session_dir / "source_metadata.json",
        {
            "source_dataset": dataset_name,
            "source_url": source_url,
            "license": license_text,
            "raw_path": str(Path(input_dir)),
            "converted_by": "convert_matrix_directory.py",
            "matrix_key": matrix_key,
            "keep_axes": list(keep_axes) if keep_axes is not None else None,
            "reducer": reducer,
            "domain_gap_note": "External radar data is not equivalent to local ISAC sensing data.",
        },
    )

    manifest_rows: list[dict[str, Any]] = []
    for frame_index, source_file in enumerate(source_files):
        matrix = project_to_2d(
            load_matrix_file(source_file, matrix_key=matrix_key),
            keep_axes=keep_axes,
            reducer=reducer,
        )
        frame_name = f"frame_{frame_index:010d}_ch0.npz"
        frame_path = frames_dir / frame_name
        np.savez_compressed(
            frame_path,
            matrix=matrix,
            frame_id=np.asarray([frame_index], dtype=np.int64),
            channel_id=np.asarray([0], dtype=np.int32),
        )
        manifest_rows.append(
            {
                "frame_path": str(frame_path.relative_to(session_dir)),
                "frame_id": frame_index,
                "channel_id": 0,
                "mode": "external",
                "timestamp": "",
                "runtime_params": {
                    "external_dataset": dataset_name,
                    "projection_reducer": reducer,
                    "keep_axes": list(keep_axes) if keep_axes is not None else None,
                },
                "metadata": {
                    "source_file": str(source_file),
                    "source_name": source_file.name,
                    "converted_shape": list(matrix.shape),
                },
                "result": None,
            }
        )
    append_jsonl(session_dir / "manifest.jsonl", manifest_rows)
    return session_dir


def main() -> int:
    args = parse_args()
    session_dir = convert_matrix_directory(
        input_dir=args.input_dir,
        output_dir=args.output_dir,
        dataset_name=args.dataset_name,
        session_name=args.session_name,
        weather_label=args.weather_label,
        weather_source=args.weather_source,
        bridge_present=args.bridge_present,
        bridge_deformation_label=args.bridge_deformation_label,
        deformation_reference=args.deformation_reference,
        displacement_mm=args.displacement_mm,
        vibration_label=args.vibration_label,
        scene_type=args.scene_type,
        site=args.site,
        source_url=args.source_url,
        license_text=args.license,
        matrix_key=args.matrix_key,
        keep_axes=parse_keep_axes(args.keep_axes),
        reducer=args.reducer,
        max_frames=args.max_frames,
        overwrite=args.overwrite,
    )
    print(f"converted external matrices to {session_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
