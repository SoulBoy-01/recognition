#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path
import statistics
from typing import Any

DEFAULT_GROUP_BY = ["session", "weather_label", "environment_type", "weather_exposure"]
DEFAULT_FEATURES = [
    "mean_power_db",
    "noise_floor_db",
    "dynamic_range_db",
    "rd_entropy",
    "cfar_density",
    "low_doppler_energy_fraction",
    "micro_doppler_energy",
    "mean_power_db_rolling_std",
]


@dataclass
class BaselineSummary:
    group_by: list[str]
    feature_names: list[str]
    rows: list[dict[str, Any]]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Analyze weather feature baselines by session/environment.")
    parser.add_argument("--features", type=Path, required=True)
    parser.add_argument("--group-by", default=",".join(DEFAULT_GROUP_BY))
    parser.add_argument("--feature", action="append", dest="features_to_analyze", default=None)
    parser.add_argument("--output-md", type=Path, required=True)
    parser.add_argument("--output-csv", type=Path, required=True)
    return parser.parse_args()


def parse_csv_list(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def analyze_features(
    features_path: str | Path,
    group_by: list[str] | None = None,
    feature_names: list[str] | None = None,
) -> BaselineSummary:
    path = Path(features_path)
    groups = group_by or list(DEFAULT_GROUP_BY)
    wanted_features = feature_names or list(DEFAULT_FEATURES)
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise RuntimeError(f"No feature rows found: {path}")

    available_features = [
        name for name in wanted_features
        if any(parse_float(row.get(name)) is not None for row in rows)
    ]
    grouped: dict[tuple[str, ...], list[dict[str, str]]] = {}
    for row in rows:
        key = tuple(str(row.get(name, "") or "") for name in groups)
        grouped.setdefault(key, []).append(row)

    output_rows: list[dict[str, Any]] = []
    for key, group_rows in sorted(grouped.items()):
        item: dict[str, Any] = {name: value for name, value in zip(groups, key)}
        item["frame_count"] = len(group_rows)
        for feature in available_features:
            values = [
                value for value in (parse_float(row.get(feature)) for row in group_rows)
                if value is not None
            ]
            if values:
                item[f"{feature}_mean"] = statistics.fmean(values)
                item[f"{feature}_std"] = statistics.pstdev(values) if len(values) > 1 else 0.0
                item[f"{feature}_min"] = min(values)
                item[f"{feature}_max"] = max(values)
            else:
                item[f"{feature}_mean"] = ""
                item[f"{feature}_std"] = ""
                item[f"{feature}_min"] = ""
                item[f"{feature}_max"] = ""
        output_rows.append(item)

    return BaselineSummary(group_by=groups, feature_names=available_features, rows=output_rows)


def parse_float(value: object) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in {float("inf"), float("-inf")}:
        return None
    return number


def write_csv_summary(path: str | Path, summary: BaselineSummary) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(summary.group_by) + ["frame_count"]
    for feature in summary.feature_names:
        fieldnames.extend([
            f"{feature}_mean",
            f"{feature}_std",
            f"{feature}_min",
            f"{feature}_max",
        ])
    with output_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in summary.rows:
            writer.writerow({key: format_value(row.get(key, "")) for key in fieldnames})


def write_markdown_summary(path: str | Path, summary: BaselineSummary) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# ISAC 天气特征基线分析报告",
        "",
        "- 报告标识: `weather_feature_baseline`",
        f"- 分组字段: `{', '.join(summary.group_by)}`",
        f"- 分析特征数: `{len(summary.feature_names)}`",
        f"- 分组数量: `{len(summary.rows)}`",
        "",
        "## 分组统计",
        "",
    ]
    fieldnames = list(summary.group_by) + ["frame_count"]
    for feature in summary.feature_names:
        fieldnames.extend([f"{feature}_mean", f"{feature}_std"])
    lines.append("| " + " | ".join(fieldnames) + " |")
    lines.append("| " + " | ".join(["---"] * len(fieldnames)) + " |")
    for row in summary.rows:
        lines.append("| " + " | ".join(format_value(row.get(name, "")) for name in fieldnames) + " |")
    lines.extend([
        "",
        "## 解读提示",
        "",
        "- 先比较同一标签下不同 session 的类内波动，再比较不同天气标签之间的类间差异。",
        "- `indoor_office_clear_baseline` 只能作为室内基线和链路验证样本，不应直接当作标准室外晴天样本。",
        "- 进入模型训练前，应优先确认 `outdoor_clear` 与 `outdoor_precipitation_or_clutter` 在多个特征上存在稳定差异。",
    ])
    output_path.write_text("\n".join(lines), encoding="utf-8")


def format_value(value: object) -> str:
    if isinstance(value, float):
        return f"{value:.6f}"
    return str(value)


def main() -> int:
    args = parse_args()
    summary = analyze_features(
        args.features,
        group_by=parse_csv_list(args.group_by),
        feature_names=args.features_to_analyze,
    )
    write_markdown_summary(args.output_md, summary)
    write_csv_summary(args.output_csv, summary)
    print(
        f"analyzed {len(summary.rows)} group(s); wrote {args.output_md} and {args.output_csv}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
