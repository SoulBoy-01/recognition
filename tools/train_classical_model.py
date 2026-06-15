#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys
from typing import Any

import numpy as np

RECOGNITION_ROOT = Path(__file__).resolve().parents[1]
if str(RECOGNITION_ROOT) not in sys.path:
    sys.path.insert(0, str(RECOGNITION_ROOT))

from tools.export_features import FEATURE_COLUMNS  # noqa: E402


def require_ml_dependencies() -> tuple[Any, Any, Any, Any, Any, Any, Any]:
    try:
        import joblib
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.linear_model import LogisticRegression
        from sklearn.metrics import classification_report, confusion_matrix
        from sklearn.model_selection import train_test_split
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
        from sklearn.svm import SVC
    except ModuleNotFoundError as exc:
        raise SystemExit(
            "Missing machine-learning dependency. Install with:\n"
            "  python -m pip install scikit-learn joblib\n"
            f"Original error: {exc}"
        ) from exc
    return (
        joblib,
        RandomForestClassifier,
        LogisticRegression,
        classification_report,
        confusion_matrix,
        train_test_split,
        make_pipeline,
        StandardScaler,
        SVC,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train a classical recognition model from features.csv.")
    parser.add_argument("--features", type=Path, required=True)
    parser.add_argument("--task", choices=["weather", "bridge"], required=True)
    parser.add_argument(
        "--model",
        choices=["random_forest", "svm", "logistic_regression"],
        default="random_forest",
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, default=None)
    parser.add_argument("--test-size", type=float, default=0.3)
    parser.add_argument("--seed", type=int, default=20260609)
    return parser.parse_args()


def load_feature_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def label_for_task(row: dict[str, str], task: str) -> str:
    if task == "weather":
        label = (row.get("weather_label") or "unknown").strip()
        if label in {"light_rain", "heavy_rain", "snow_or_sleet"}:
            return "precipitation_or_clutter"
        return label
    deformation = (row.get("bridge_deformation_label") or "unknown").strip()
    if deformation in {"normal", "possible_deformation", "deformation_anomaly"}:
        return deformation
    return "unknown"


def build_xy(rows: list[dict[str, str]], task: str) -> tuple[np.ndarray, np.ndarray, list[str]]:
    x_values: list[list[float]] = []
    y_values: list[str] = []
    for row in rows:
        label = label_for_task(row, task)
        if label == "unknown":
            continue
        values = []
        for name in FEATURE_COLUMNS:
            raw = row.get(name, "")
            try:
                value = float(raw)
            except (TypeError, ValueError):
                value = 0.0
            if not np.isfinite(value):
                value = 0.0
            values.append(value)
        x_values.append(values)
        y_values.append(label)
    if not x_values:
        raise RuntimeError(f"No labeled rows available for task={task}")
    return np.asarray(x_values, dtype=np.float32), np.asarray(y_values), list(FEATURE_COLUMNS)


def make_estimator(args: argparse.Namespace, deps: tuple[Any, ...]) -> Any:
    (
        _joblib,
        RandomForestClassifier,
        LogisticRegression,
        _classification_report,
        _confusion_matrix,
        _train_test_split,
        make_pipeline,
        StandardScaler,
        SVC,
    ) = deps
    if args.model == "random_forest":
        return RandomForestClassifier(
            n_estimators=200,
            max_depth=8,
            class_weight="balanced",
            random_state=args.seed,
        )
    if args.model == "svm":
        return make_pipeline(StandardScaler(), SVC(gamma="scale", class_weight="balanced", probability=True))
    if args.model == "logistic_regression":
        return make_pipeline(
            StandardScaler(),
            LogisticRegression(max_iter=1000, class_weight="balanced", random_state=args.seed),
        )
    raise ValueError(args.model)


def write_report(
    path: Path,
    args: argparse.Namespace,
    feature_names: list[str],
    y_test: np.ndarray,
    y_pred: np.ndarray,
    classification_report_text: str,
    confusion: np.ndarray,
    labels: list[str],
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# {args.task} classical model report",
        "",
        f"- 模型: `{args.model}`",
        f"- 特征文件: `{args.features}`",
        f"- 输出模型: `{args.output}`",
        f"- 测试样本数: `{len(y_test)}`",
        f"- 特征数: `{len(feature_names)}`",
        "",
        "## 分类报告",
        "",
        "```text",
        classification_report_text,
        "```",
        "",
        "## 混淆矩阵",
        "",
        f"标签顺序: `{labels}`",
        "",
        "```text",
        np.array2string(confusion),
        "```",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    args = parse_args()
    deps = require_ml_dependencies()
    (
        joblib,
        _RandomForestClassifier,
        _LogisticRegression,
        classification_report,
        confusion_matrix,
        train_test_split,
        _make_pipeline,
        _StandardScaler,
        _SVC,
    ) = deps
    rows = load_feature_rows(args.features)
    x, y, feature_names = build_xy(rows, args.task)
    labels = sorted(set(y.tolist()))
    if len(labels) < 2:
        raise RuntimeError(f"Need at least two classes for task={args.task}, got {labels}")
    stratify = y if min(np.count_nonzero(y == label) for label in labels) >= 2 else None
    x_train, x_test, y_train, y_test = train_test_split(
        x,
        y,
        test_size=args.test_size,
        random_state=args.seed,
        stratify=stratify,
    )
    estimator = make_estimator(args, deps)
    estimator.fit(x_train, y_train)
    y_pred = estimator.predict(x_test)
    report_text = classification_report(y_test, y_pred, labels=labels, zero_division=0)
    confusion = confusion_matrix(y_test, y_pred, labels=labels)
    artifact = {
        "task": args.task,
        "model": args.model,
        "feature_names": feature_names,
        "labels": labels,
        "estimator": estimator,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, args.output)
    if args.report is not None:
        write_report(args.report, args, feature_names, y_test, y_pred, report_text, confusion, labels)
    print(f"trained {args.model} for task={args.task}; saved {args.output}")
    if args.report is not None:
        print(f"wrote report {args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
