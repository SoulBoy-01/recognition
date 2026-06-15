#!/usr/bin/env python3
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import sys

RECOGNITION_ROOT = Path(__file__).resolve().parents[1]
if str(RECOGNITION_ROOT) not in sys.path:
    sys.path.insert(0, str(RECOGNITION_ROOT))

from tools.validate_dataset import discover_sessions, load_json, load_jsonl  # noqa: E402


@dataclass
class CountItem:
    sessions: int = 0
    frames: int = 0


@dataclass
class SessionLabelSummary:
    session: str
    frame_count: int
    weather_label: str
    weather_source: str
    bridge_present: str
    bridge_deformation_label: str
    scene_type: str
    site: str


@dataclass
class DatasetLabelSummary:
    dataset_dir: Path
    session_count: int = 0
    frame_count: int = 0
    weather_labels: dict[str, CountItem] = field(default_factory=dict)
    bridge_present: dict[str, CountItem] = field(default_factory=dict)
    bridge_deformation_labels: dict[str, CountItem] = field(default_factory=dict)
    scene_types: dict[str, CountItem] = field(default_factory=dict)
    sites: dict[str, CountItem] = field(default_factory=dict)
    sessions: list[SessionLabelSummary] = field(default_factory=list)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Summarize labels and frame counts in an ISAC dataset.")
    parser.add_argument("--dataset-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown")
    return parser.parse_args()


def summarize_dataset_labels(dataset_dir: str | Path) -> DatasetLabelSummary:
    dataset_path = Path(dataset_dir)
    sessions = discover_sessions(session_dir=None, dataset_dir=dataset_path)
    summary = DatasetLabelSummary(dataset_dir=dataset_path)
    for session_dir in sessions:
        errors: list[str] = []
        labels = load_json(session_dir / "labels.json", errors)
        manifest_rows = load_jsonl(session_dir / "manifest.jsonl", errors)
        frame_count = len(manifest_rows)
        item = SessionLabelSummary(
            session=session_dir.name,
            frame_count=frame_count,
            weather_label=str(labels.get("weather_label", "unknown") or "unknown"),
            weather_source=str(labels.get("weather_source", "unknown") or "unknown"),
            bridge_present=str(labels.get("bridge_present", "unknown") or "unknown").lower(),
            bridge_deformation_label=str(labels.get("bridge_deformation_label", "unknown") or "unknown"),
            scene_type=str(labels.get("scene_type", "unknown") or "unknown"),
            site=str(labels.get("site", "unknown") or "unknown"),
        )
        summary.sessions.append(item)
        summary.session_count += 1
        summary.frame_count += frame_count
        increment(summary.weather_labels, item.weather_label, frame_count)
        increment(summary.bridge_present, item.bridge_present, frame_count)
        increment(summary.bridge_deformation_labels, item.bridge_deformation_label, frame_count)
        increment(summary.scene_types, item.scene_type, frame_count)
        increment(summary.sites, item.site, frame_count)
    return summary


def increment(counts: dict[str, CountItem], key: str, frame_count: int) -> None:
    item = counts.setdefault(key, CountItem())
    item.sessions += 1
    item.frames += frame_count


def summary_to_dict(summary: DatasetLabelSummary) -> dict:
    data = asdict(summary)
    data["dataset_dir"] = str(summary.dataset_dir)
    return data


def write_markdown_report(path: Path, summary: DatasetLabelSummary) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# ISAC 数据集标签统计报告",
        "",
        f"- 数据集目录: `{summary.dataset_dir}`",
        f"- session 总数: `{summary.session_count}`",
        f"- frame 总数: `{summary.frame_count}`",
        "",
        "## 天气标签",
        "",
        count_table(summary.weather_labels),
        "",
        "## 桥梁存在字段",
        "",
        count_table(summary.bridge_present),
        "",
        "## 桥梁形变标签",
        "",
        count_table(summary.bridge_deformation_labels),
        "",
        "## 场景类型",
        "",
        count_table(summary.scene_types),
        "",
        "## 采集地点",
        "",
        count_table(summary.sites),
        "",
        "## Session 明细",
        "",
        "| session | frames | weather_label | weather_source | bridge_present | bridge_deformation_label | scene_type | site |",
        "| --- | ---: | --- | --- | --- | --- | --- | --- |",
    ]
    for item in summary.sessions:
        lines.append(
            f"| {item.session} | {item.frame_count} | {item.weather_label} | "
            f"{item.weather_source} | {item.bridge_present} | {item.bridge_deformation_label} | {item.scene_type} | {item.site} |"
        )
    path.write_text("\n".join(lines), encoding="utf-8")


def count_table(counts: dict[str, CountItem]) -> str:
    lines = [
        "| 标签 | sessions | frames |",
        "| --- | ---: | ---: |",
    ]
    for label, item in sorted(counts.items()):
        lines.append(f"| {label} | {item.sessions} | {item.frames} |")
    return "\n".join(lines)


def write_json_report(path: Path, summary: DatasetLabelSummary) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(summary_to_dict(summary), ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> int:
    args = parse_args()
    summary = summarize_dataset_labels(args.dataset_dir)
    if args.output is None:
        print(json.dumps(summary_to_dict(summary), ensure_ascii=False, indent=2))
        return 0
    if args.format == "json":
        write_json_report(args.output, summary)
    else:
        write_markdown_report(args.output, summary)
    print(f"wrote label summary report {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
