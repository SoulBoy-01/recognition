#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Any

import numpy as np

RECOGNITION_ROOT = Path(__file__).resolve().parents[1]
if str(RECOGNITION_ROOT) not in sys.path:
    sys.path.insert(0, str(RECOGNITION_ROOT))

from tools.train_classical_model import build_xy, load_feature_rows, require_ml_dependencies  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate a trained classical recognition model.")
    parser.add_argument("--features", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=None)
    return parser.parse_args()


def write_report(
    path: Path,
    model_path: Path,
    feature_path: Path,
    artifact: dict[str, Any],
    report_text: str,
    confusion: np.ndarray,
    sample_count: int,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# {artifact['task']} model evaluation",
        "",
        f"- 模型文件: `{model_path}`",
        f"- 特征文件: `{feature_path}`",
        f"- 模型类型: `{artifact.get('model', 'unknown')}`",
        f"- 样本数: `{sample_count}`",
        f"- 标签顺序: `{artifact['labels']}`",
        "",
        "## 分类报告",
        "",
        "```text",
        report_text,
        "```",
        "",
        "## 混淆矩阵",
        "",
        "```text",
        np.array2string(confusion),
        "```",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    args = parse_args()
    (
        joblib,
        _RandomForestClassifier,
        _LogisticRegression,
        classification_report,
        confusion_matrix,
        _train_test_split,
        _make_pipeline,
        _StandardScaler,
        _SVC,
    ) = require_ml_dependencies()
    artifact = joblib.load(args.model)
    if not isinstance(artifact, dict) or "estimator" not in artifact:
        raise RuntimeError(f"Unsupported model artifact: {args.model}")
    rows = load_feature_rows(args.features)
    x, y, _feature_names = build_xy(rows, str(artifact["task"]))
    y_pred = artifact["estimator"].predict(x)
    labels = list(artifact["labels"])
    report_text = classification_report(y, y_pred, labels=labels, zero_division=0)
    confusion = confusion_matrix(y, y_pred, labels=labels)
    if args.output is not None:
        write_report(args.output, args.model, args.features, artifact, report_text, confusion, len(y))
        print(f"wrote report {args.output}")
    else:
        print(report_text)
        print("Confusion matrix:")
        print(confusion)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
