#!/usr/bin/env python3
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import json
from pathlib import Path
import sys
from typing import Any

import numpy as np

RECOGNITION_ROOT = Path(__file__).resolve().parents[1]
if str(RECOGNITION_ROOT) not in sys.path:
    sys.path.insert(0, str(RECOGNITION_ROOT))


WEATHER_LABELS = {
    "unknown",
    "clear",
    "light_rain",
    "heavy_rain",
    "fog",
    "snow_or_sleet",
    "precipitation_or_clutter",
}
WEATHER_SOURCES = {"manual", "weather_api", "weather_station", "video_note", "synthetic", "external", ""}
BRIDGE_PRESENT_VALUES = {"unknown", "true", "false"}
BRIDGE_DEFORMATION_LABELS = {"unknown", "normal", "possible_deformation", "deformation_anomaly"}
VIBRATION_LABELS = {"unknown", "stable", "abnormal"}
SCENE_TYPES = {
    "bridge",
    "road",
    "building",
    "guardrail",
    "parked_vehicle",
    "open_area",
    "unknown",
}
REQUIRED_LABEL_FIELDS = [
    "weather_label",
    "weather_source",
    "bridge_present",
    "bridge_deformation_label",
    "scene_type",
    "site",
]
REQUIRED_MANIFEST_FIELDS = [
    "frame_path",
    "frame_id",
    "channel_id",
    "mode",
    "timestamp",
]


@dataclass
class SessionValidationResult:
    session_dir: Path
    ok: bool
    frame_count: int = 0
    weather_label: str = "unknown"
    bridge_present: str = "unknown"
    bridge_deformation_label: str = "unknown"
    scene_type: str = "unknown"
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate ISAC weather and bridge-deformation dataset sessions.")
    parser.add_argument("--session-dir", type=Path, default=None)
    parser.add_argument("--dataset-dir", type=Path, default=None)
    parser.add_argument("--output", type=Path, default=None, help="Optional Markdown report path.")
    parser.add_argument("--no-npz-check", action="store_true", help="Skip loading frame npz files.")
    return parser.parse_args()


def load_json(path: Path, errors: list[str]) -> dict[str, Any]:
    if not path.exists():
        errors.append(f"missing file: {path.name}")
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        errors.append(f"invalid json {path.name}: {exc}")
        return {}
    if not isinstance(data, dict):
        errors.append(f"{path.name} must be a JSON object")
        return {}
    return data


def load_jsonl(path: Path, errors: list[str]) -> list[dict[str, Any]]:
    if not path.exists():
        errors.append(f"missing file: {path.name}")
        return []
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            text = line.strip()
            if not text:
                continue
            try:
                data = json.loads(text)
            except json.JSONDecodeError as exc:
                errors.append(f"invalid manifest json at line {line_no}: {exc}")
                continue
            if not isinstance(data, dict):
                errors.append(f"manifest line {line_no} must be a JSON object")
                continue
            rows.append(data)
    return rows


def validate_session(session_dir: str | Path, check_npz: bool = True) -> SessionValidationResult:
    path = Path(session_dir)
    errors: list[str] = []
    warnings: list[str] = []
    labels = load_json(path / "labels.json", errors)
    manifest_rows = load_jsonl(path / "manifest.jsonl", errors)

    for field_name in REQUIRED_LABEL_FIELDS:
        if field_name not in labels:
            errors.append(f"labels.json missing required field: {field_name}")

    weather_label = str(labels.get("weather_label", "unknown") or "unknown")
    weather_source = str(labels.get("weather_source", "") or "")
    bridge_present = str(labels.get("bridge_present", "unknown") or "unknown").lower()
    bridge_deformation_label = str(labels.get("bridge_deformation_label", "unknown") or "unknown")
    vibration_label = str(labels.get("vibration_label", "unknown") or "unknown")
    scene_type = str(labels.get("scene_type", "unknown") or "unknown")

    if weather_label not in WEATHER_LABELS:
        errors.append(f"invalid weather_label: {weather_label}")
    if weather_source not in WEATHER_SOURCES:
        errors.append(f"invalid weather_source: {weather_source}")
    if bridge_present not in BRIDGE_PRESENT_VALUES:
        errors.append(f"invalid bridge_present: {bridge_present}")
    if bridge_deformation_label not in BRIDGE_DEFORMATION_LABELS:
        errors.append(f"invalid bridge_deformation_label: {bridge_deformation_label}")
    if (
        bridge_deformation_label in {"normal", "possible_deformation", "deformation_anomaly"}
        and bridge_present != "true"
    ):
        warnings.append(
            "bridge_deformation_label is set but bridge_present is not true; "
            "deformation labels should normally describe a monitored bridge scene"
        )
    if vibration_label not in VIBRATION_LABELS:
        errors.append(f"invalid vibration_label: {vibration_label}")
    deformation_reference = str(labels.get("deformation_reference", "unknown") or "unknown")
    if bridge_deformation_label == "deformation_anomaly" and deformation_reference == "unknown":
        warnings.append(
            "deformation_anomaly has no deformation_reference; record how the anomaly label was obtained"
        )
    if labels.get("displacement_mm") is not None:
        try:
            float(labels.get("displacement_mm"))
        except (TypeError, ValueError):
            errors.append(f"invalid displacement_mm: {labels.get('displacement_mm')!r}")
    if scene_type not in SCENE_TYPES:
        errors.append(f"invalid scene_type: {scene_type}")
    if not str(labels.get("site", "")).strip():
        warnings.append("site is empty; real-data sessions should use a stable site id")

    if not manifest_rows:
        errors.append("manifest.jsonl has no frame rows")

    frame_ids: set[int] = set()
    for row_index, row in enumerate(manifest_rows, start=1):
        for field_name in REQUIRED_MANIFEST_FIELDS:
            if field_name not in row:
                errors.append(f"manifest line {row_index} missing required field: {field_name}")
        frame_path_value = str(row.get("frame_path", "") or "")
        if not frame_path_value:
            continue
        frame_path = path / frame_path_value
        if not frame_path.exists():
            errors.append(f"missing frame file: {frame_path_value}")
            continue
        if check_npz:
            validate_npz(frame_path, row_index, errors)
        try:
            frame_ids.add(int(row.get("frame_id")))
        except (TypeError, ValueError):
            errors.append(f"manifest line {row_index} has invalid frame_id: {row.get('frame_id')!r}")

    if len(frame_ids) != len(manifest_rows):
        warnings.append("frame_id contains duplicates or invalid values")

    return SessionValidationResult(
        session_dir=path,
        ok=not errors,
        frame_count=len(manifest_rows),
        weather_label=weather_label,
        bridge_present=bridge_present,
        bridge_deformation_label=bridge_deformation_label,
        scene_type=scene_type,
        errors=errors,
        warnings=warnings,
    )


def validate_npz(path: Path, row_index: int, errors: list[str]) -> None:
    try:
        with np.load(path, allow_pickle=False) as data:
            names = set(data.files)
            for name in ["matrix", "frame_id", "channel_id"]:
                if name not in names:
                    errors.append(f"{path.name} missing npz array: {name}")
            if "matrix" in names:
                matrix = np.asarray(data["matrix"])
                if matrix.ndim != 2:
                    errors.append(f"{path.name} matrix must be 2D, got shape={matrix.shape}")
                if matrix.size == 0:
                    errors.append(f"{path.name} matrix is empty")
    except Exception as exc:  # noqa: BLE001 - report corrupt user data without crashing.
        errors.append(f"failed to load frame npz at manifest line {row_index}: {path.name}: {exc}")


def discover_sessions(session_dir: Path | None, dataset_dir: Path | None) -> list[Path]:
    if session_dir is not None:
        return [session_dir]
    if dataset_dir is None:
        raise ValueError("Provide --session-dir or --dataset-dir")
    sessions_root = dataset_dir / "sessions"
    root = sessions_root if sessions_root.exists() else dataset_dir
    sessions = sorted(path for path in root.iterdir() if path.is_dir() and (path / "manifest.jsonl").exists())
    if not sessions:
        raise FileNotFoundError(f"No sessions with manifest.jsonl found under {dataset_dir}")
    return sessions


def write_report(path: Path, results: list[SessionValidationResult]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ok_count = sum(1 for item in results if item.ok)
    frame_count = sum(item.frame_count for item in results)
    lines = [
        "# ISAC 识别数据集校验报告",
        "",
        f"- session 总数: `{len(results)}`",
        f"- 通过 session 数: `{ok_count}`",
        f"- 失败 session 数: `{len(results) - ok_count}`",
        f"- frame 总数: `{frame_count}`",
        "",
        "## Session 明细",
        "",
        "| session | 状态 | frames | weather_label | bridge_present | bridge_deformation_label | scene_type | errors | warnings |",
        "| --- | --- | ---: | --- | --- | --- | --- | ---: | ---: |",
    ]
    for result in results:
        status = "pass" if result.ok else "fail"
        lines.append(
            f"| {result.session_dir.name} | {status} | {result.frame_count} | "
            f"{result.weather_label} | {result.bridge_present} | {result.bridge_deformation_label} | {result.scene_type} | "
            f"{len(result.errors)} | {len(result.warnings)} |"
        )
    for result in results:
        if not result.errors and not result.warnings:
            continue
        lines.extend(["", f"## {result.session_dir.name}"])
        if result.errors:
            lines.append("")
            lines.append("### Errors")
            lines.extend(f"- {item}" for item in result.errors)
        if result.warnings:
            lines.append("")
            lines.append("### Warnings")
            lines.extend(f"- {item}" for item in result.warnings)
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    args = parse_args()
    sessions = discover_sessions(args.session_dir, args.dataset_dir)
    results = [validate_session(session, check_npz=not args.no_npz_check) for session in sessions]
    if args.output is not None:
        write_report(args.output, results)
        print(f"wrote validation report {args.output}")
    for result in results:
        status = "PASS" if result.ok else "FAIL"
        print(
            f"{status} {result.session_dir} "
            f"frames={result.frame_count} errors={len(result.errors)} warnings={len(result.warnings)}"
        )
    return 0 if all(result.ok for result in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
