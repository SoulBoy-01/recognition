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

from tools.summarize_dataset_labels import CountItem, summarize_dataset_labels  # noqa: E402


@dataclass
class LabelBalanceResult:
    task: str
    ok: bool
    class_counts: dict[str, CountItem]
    ignored_sessions: int = 0
    issues: list[str] = field(default_factory=list)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Check whether dataset labels are sufficient for training.")
    parser.add_argument("--dataset-dir", type=Path, required=True)
    parser.add_argument("--task", choices=["weather", "bridge"], required=True)
    parser.add_argument("--min-classes", type=int, default=2)
    parser.add_argument("--min-sessions-per-class", type=int, default=1)
    parser.add_argument("--min-frames-per-class", type=int, default=1)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown")
    return parser.parse_args()


def check_label_balance(
    dataset_dir: str | Path,
    task: str,
    min_classes: int = 2,
    min_sessions_per_class: int = 1,
    min_frames_per_class: int = 1,
) -> LabelBalanceResult:
    summary = summarize_dataset_labels(dataset_dir)
    counts: dict[str, CountItem] = {}
    ignored = 0
    for session in summary.sessions:
        label = training_label(
            task,
            session.weather_label,
            session.bridge_present,
            session.bridge_deformation_label,
        )
        if label is None:
            ignored += 1
            continue
        item = counts.setdefault(label, CountItem())
        item.sessions += 1
        item.frames += session.frame_count

    issues: list[str] = []
    if len(counts) < min_classes:
        issues.append(f"有效类别数不足: got {len(counts)}, need {min_classes}")
    for label, item in sorted(counts.items()):
        if item.sessions < min_sessions_per_class:
            issues.append(
                f"{label} session 数不足: got {item.sessions}, need {min_sessions_per_class}"
            )
        if item.frames < min_frames_per_class:
            issues.append(
                f"{label} frame 数不足: got {item.frames}, need {min_frames_per_class}"
            )

    return LabelBalanceResult(
        task=task,
        ok=not issues,
        class_counts=counts,
        ignored_sessions=ignored,
        issues=issues,
    )


def training_label(
    task: str,
    weather_label: str,
    bridge_present: str,
    bridge_deformation_label: str = "unknown",
) -> str | None:
    if task == "weather":
        label = (weather_label or "unknown").strip()
        if label == "unknown":
            return None
        if label in {"light_rain", "heavy_rain", "snow_or_sleet"}:
            return "precipitation_or_clutter"
        return label
    if task == "bridge":
        label = (bridge_deformation_label or "unknown").strip()
        if label in {"normal", "possible_deformation", "deformation_anomaly"}:
            return label
        return None
    raise ValueError(f"Unsupported task: {task}")


def result_to_dict(result: LabelBalanceResult) -> dict:
    return asdict(result)


def write_markdown_report(path: Path, result: LabelBalanceResult) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# ISAC 标签均衡检查报告",
        "",
        f"- 任务: `{result.task}`",
        f"- 状态: `{'pass' if result.ok else 'fail'}`",
        f"- 忽略 unknown session 数: `{result.ignored_sessions}`",
        "",
        "## 类别统计",
        "",
        "| 类别 | sessions | frames |",
        "| --- | ---: | ---: |",
    ]
    for label, item in sorted(result.class_counts.items()):
        lines.append(f"| {label} | {item.sessions} | {item.frames} |")
    if result.issues:
        lines.extend(["", "## 问题", ""])
        lines.extend(f"- {issue}" for issue in result.issues)
    else:
        lines.extend(["", "## 结论", "", "- 当前标签数量满足本次检查阈值。"])
    path.write_text("\n".join(lines), encoding="utf-8")


def write_json_report(path: Path, result: LabelBalanceResult) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result_to_dict(result), ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> int:
    args = parse_args()
    result = check_label_balance(
        args.dataset_dir,
        task=args.task,
        min_classes=args.min_classes,
        min_sessions_per_class=args.min_sessions_per_class,
        min_frames_per_class=args.min_frames_per_class,
    )
    if args.output is not None:
        if args.format == "json":
            write_json_report(args.output, result)
        else:
            write_markdown_report(args.output, result)
        print(f"wrote label balance report {args.output}")
    else:
        print(json.dumps(result_to_dict(result), ensure_ascii=False, indent=2))
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
