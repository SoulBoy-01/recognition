#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Any

import numpy as np

RECOGNITION_ROOT = Path(__file__).resolve().parents[1]
if str(RECOGNITION_ROOT) not in sys.path:
    sys.path.insert(0, str(RECOGNITION_ROOT))

from openisac_recognition.models import ClassicalModelRecognizer  # noqa: E402
from openisac_recognition.tasks import BridgeRecognizer, WeatherRecognizer  # noqa: E402
from openisac_recognition.types import RecognitionFrame, TaskPrediction  # noqa: E402
from tools.predict_with_model import frame_id_from_row, row_to_features  # noqa: E402


@dataclass
class Metrics:
    accuracy: float
    macro_precision: float
    macro_recall: float
    macro_f1: float
    labels: list[str]
    confusion: list[list[int]]
    per_label: dict[str, dict[str, float]]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compare heuristic baseline and a trained classical model on features.csv."
    )
    parser.add_argument("--task", choices=["weather", "bridge"], required=True)
    parser.add_argument("--features", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def load_feature_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def target_label(row: dict[str, str], task: str) -> str:
    if task == "weather":
        return normalize_label("weather", (row.get("weather_label") or "unknown").strip())
    bridge = (row.get("bridge_present") or "unknown").strip().lower()
    if bridge == "true":
        return "bridge_like_static_structure"
    if bridge == "false":
        return "no_bridge_evidence"
    return "unknown"


def normalize_label(task: str, label: str) -> str:
    if task == "weather" and label in {"light_rain", "heavy_rain", "snow_or_sleet"}:
        return "precipitation_or_clutter"
    if task == "bridge":
        if label == "bridge_present":
            return "bridge_like_static_structure"
        if label == "bridge_absent":
            return "no_bridge_evidence"
    return label or "unknown"


def make_frame(row: dict[str, str], fallback: int) -> RecognitionFrame:
    return RecognitionFrame(
        frame_id=frame_id_from_row(row, fallback),
        matrix=np.zeros((1, 1), dtype=np.complex64),
        metadata={},
    )


def baseline_recognizer(task: str) -> object:
    if task == "weather":
        return WeatherRecognizer()
    if task == "bridge":
        return BridgeRecognizer()
    raise ValueError(task)


def predict_one(recognizer: object, frame: RecognitionFrame, features: dict[str, float]) -> TaskPrediction:
    predict = getattr(recognizer, "predict")
    return predict(frame, features)


def compute_metrics(y_true: list[str], y_pred: list[str]) -> Metrics:
    labels = sorted(set(y_true) | set(y_pred))
    index = {label: idx for idx, label in enumerate(labels)}
    confusion = [[0 for _ in labels] for _ in labels]
    for expected, predicted in zip(y_true, y_pred):
        confusion[index[expected]][index[predicted]] += 1

    total = len(y_true)
    hits = sum(1 for expected, predicted in zip(y_true, y_pred) if expected == predicted)
    per_label: dict[str, dict[str, float]] = {}
    precisions = []
    recalls = []
    f1s = []
    for label, idx in index.items():
        tp = confusion[idx][idx]
        fp = sum(confusion[row][idx] for row in range(len(labels))) - tp
        fn = sum(confusion[idx]) - tp
        support = sum(confusion[idx])
        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = (2.0 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
        per_label[label] = {
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "support": float(support),
        }
        precisions.append(precision)
        recalls.append(recall)
        f1s.append(f1)

    return Metrics(
        accuracy=hits / total if total else 0.0,
        macro_precision=sum(precisions) / len(precisions) if precisions else 0.0,
        macro_recall=sum(recalls) / len(recalls) if recalls else 0.0,
        macro_f1=sum(f1s) / len(f1s) if f1s else 0.0,
        labels=labels,
        confusion=confusion,
        per_label=per_label,
    )


def compare_task(task: str, features_path: Path, model_path: Path, output_path: Path) -> dict[str, Any]:
    rows = load_feature_rows(features_path)
    baseline = baseline_recognizer(task)
    classical = ClassicalModelRecognizer.from_artifact(model_path)
    if classical.task != task:
        raise RuntimeError(f"Expected {task} model, got task={classical.task}: {model_path}")

    y_true: list[str] = []
    baseline_pred: list[str] = []
    classical_pred: list[str] = []
    skipped = 0
    for row_index, row in enumerate(rows, start=1):
        expected = target_label(row, task)
        if expected == "unknown":
            skipped += 1
            continue
        features = row_to_features(row)
        frame = make_frame(row, row_index)
        y_true.append(expected)
        baseline_prediction = predict_one(baseline, frame, features)
        classical_prediction = classical.predict(frame, features)
        baseline_pred.append(normalize_label(task, baseline_prediction.label))
        classical_pred.append(normalize_label(task, classical_prediction.label))

    if not y_true:
        raise RuntimeError(f"No labeled rows available for task={task}: {features_path}")

    baseline_metrics = compute_metrics(y_true, baseline_pred)
    classical_metrics = compute_metrics(y_true, classical_pred)
    result: dict[str, Any] = {
        "task": task,
        "features": str(features_path),
        "model": str(model_path),
        "model_type": f"classical:{classical.model_name}",
        "sample_count": len(y_true),
        "skipped_rows": skipped,
        "baseline": baseline_metrics,
        "classical": classical_metrics,
    }
    write_report(output_path, result)
    return result


def write_report(path: Path, result: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    task = str(result["task"])
    baseline: Metrics = result["baseline"]
    classical: Metrics = result["classical"]
    model_type = str(result["model_type"])
    lines = [
        f"# {task} baseline vs classical model 对比评估",
        "",
        f"- 特征文件: `{result['features']}`",
        f"- 模型文件: `{result['model']}`",
        f"- 模型类型: `{model_type}`",
        f"- 有效样本数: `{result['sample_count']}`",
        f"- 跳过未标注样本数: `{result['skipped_rows']}`",
        "",
        "## 总体指标",
        "",
        "| 方法 | accuracy | macro_precision | macro_recall | macro_f1 |",
        "| --- | ---: | ---: | ---: | ---: |",
        metrics_row("启发式 baseline", baseline),
        metrics_row(model_type, classical),
        "",
        "## 启发式 baseline 分类明细",
        "",
        per_label_table(baseline),
        "",
        "## classical 模型分类明细",
        "",
        per_label_table(classical),
        "",
        "## 启发式 baseline 混淆矩阵",
        "",
        confusion_block(baseline),
        "",
        "## classical 模型混淆矩阵",
        "",
        confusion_block(classical),
        "",
        "## 说明",
        "",
        "- 合成数据只用于验证工程链路，不代表真实识别准确率。",
        "- 真实效果需要使用真实采集、人工标注、独立测试集和跨场景评估。",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def metrics_row(name: str, metrics: Metrics) -> str:
    return (
        f"| {name} | {metrics.accuracy:.4f} | {metrics.macro_precision:.4f} | "
        f"{metrics.macro_recall:.4f} | {metrics.macro_f1:.4f} |"
    )


def per_label_table(metrics: Metrics) -> str:
    lines = [
        "| 标签 | precision | recall | f1 | support |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for label in metrics.labels:
        item = metrics.per_label[label]
        lines.append(
            f"| {label} | {item['precision']:.4f} | {item['recall']:.4f} | "
            f"{item['f1']:.4f} | {int(item['support'])} |"
        )
    return "\n".join(lines)


def confusion_block(metrics: Metrics) -> str:
    lines = [
        f"标签顺序: `{metrics.labels}`",
        "",
        "```text",
        np.array2string(np.asarray(metrics.confusion, dtype=int)),
        "```",
    ]
    return "\n".join(lines)


def main() -> int:
    args = parse_args()
    result = compare_task(args.task, args.features, args.model, args.output)
    print(
        f"wrote comparison report for task={result['task']} "
        f"with {result['sample_count']} samples to {args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
