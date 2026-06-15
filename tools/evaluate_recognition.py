#!/usr/bin/env python3
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
from typing import Any


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate or summarize recognition JSONL output.")
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument(
        "--labels",
        type=Path,
        default=None,
        help="Optional labels JSON with weather_label / bridge_deformation_label.",
    )
    args = parser.parse_args()

    rows = load_jsonl(args.predictions)
    if not rows:
        raise RuntimeError(f"No prediction rows found: {args.predictions}")

    weather_counts = Counter(
        row.get("predictions", {}).get("weather", {}).get("label", "missing")
        for row in rows
    )
    bridge_counts = Counter(
        row.get("predictions", {}).get("bridge", {}).get("label", "missing")
        for row in rows
    )
    print("Weather label counts:")
    for label, count in weather_counts.most_common():
        print(f"  {label}: {count}")
    print("Bridge label counts:")
    for label, count in bridge_counts.most_common():
        print(f"  {label}: {count}")

    if args.labels is not None and args.labels.exists():
        labels = json.loads(args.labels.read_text(encoding="utf-8"))
        expected_weather = labels.get("weather_label")
        if expected_weather:
            hits = sum(
                row.get("predictions", {}).get("weather", {}).get("label") == expected_weather
                for row in rows
            )
            print(f"Weather accuracy against session label {expected_weather!r}: {hits / len(rows):.3f}")
        expected_bridge = labels.get("bridge_deformation_label")
        if expected_bridge in {"normal", "possible_deformation", "deformation_anomaly"}:
            hits = sum(
                row.get("predictions", {}).get("bridge", {}).get("label") == expected_bridge
                for row in rows
            )
            print(
                "Bridge deformation label accuracy against session label "
                f"{expected_bridge!r}: {hits / len(rows):.3f}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
