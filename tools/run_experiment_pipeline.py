#!/usr/bin/env python3
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import shutil
import sys
from typing import Any

import numpy as np

RECOGNITION_ROOT = Path(__file__).resolve().parents[1]
if str(RECOGNITION_ROOT) not in sys.path:
    sys.path.insert(0, str(RECOGNITION_ROOT))

from openisac_recognition.config import load_recognition_config  # noqa: E402
from openisac_recognition.features import FeatureExtractor  # noqa: E402
from tools.compare_baseline_model import compare_task  # noqa: E402
from tools.evaluate_model import write_report as write_eval_report  # noqa: E402
from tools.export_features import (  # noqa: E402
    discover_sessions as discover_feature_sessions,
    export_session,
    write_csv,
)
from tools.train_classical_model import (  # noqa: E402
    build_xy,
    load_feature_rows,
    make_estimator,
    require_ml_dependencies,
    write_report as write_train_report,
)
from tools.validate_dataset import (  # noqa: E402
    discover_sessions as discover_validation_sessions,
    validate_session,
    write_report as write_validation_report,
)


MODEL_CHOICES = ["random_forest", "svm", "logistic_regression"]


@dataclass
class ExperimentResult:
    status: str
    experiment_dir: Path
    validation_report: Path
    features_csv: Path
    model_path: Path | None = None
    train_report: Path | None = None
    eval_report: Path | None = None
    comparison_report: Path | None = None
    summary_report: Path | None = None
    skipped_reason: str = ""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run an end-to-end ISAC recognition experiment pipeline."
    )
    parser.add_argument("--dataset-dir", type=Path, required=True)
    parser.add_argument("--task", choices=["weather", "bridge"], required=True)
    parser.add_argument("--experiment-name", default="")
    parser.add_argument("--output-root", type=Path, default=Path("reports/experiments"))
    parser.add_argument("--model", choices=MODEL_CHOICES, default="random_forest")
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--test-size", type=float, default=0.3)
    parser.add_argument("--seed", type=int, default=20260609)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument(
        "--strict-training",
        action="store_true",
        help="Fail instead of writing a skipped-training summary when labels are insufficient.",
    )
    return parser.parse_args()


def default_experiment_name(dataset_dir: Path, task: str, model_name: str) -> str:
    return f"{dataset_dir.name}_{task}_{model_name}"


def prepare_experiment_dir(output_root: Path, experiment_name: str, overwrite: bool) -> Path:
    experiment_dir = output_root / experiment_name
    if experiment_dir.exists():
        if not overwrite:
            raise FileExistsError(f"Experiment output already exists: {experiment_dir}")
        shutil.rmtree(experiment_dir)
    experiment_dir.mkdir(parents=True, exist_ok=True)
    return experiment_dir


def validate_dataset_to_report(dataset_dir: Path, output_path: Path) -> None:
    sessions = discover_validation_sessions(session_dir=None, dataset_dir=dataset_dir)
    results = [validate_session(session, check_npz=True) for session in sessions]
    write_validation_report(output_path, results)
    if not all(result.ok for result in results):
        raise RuntimeError(f"Dataset validation failed; see {output_path}")


def export_features_to_csv(dataset_dir: Path, config_path: Path | None, output_path: Path) -> int:
    cfg = load_recognition_config(config_path)
    sessions = discover_feature_sessions(session_dir=None, dataset_dir=dataset_dir)
    rows: list[dict[str, Any]] = []
    for session in sessions:
        extractor = FeatureExtractor(cfg.get("features", {}))
        rows.extend(export_session(session, extractor))
    if not rows:
        raise RuntimeError(f"No feature rows exported from {dataset_dir}")
    write_csv(output_path, rows)
    return len(rows)


def train_model_from_features(
    features_path: Path,
    task: str,
    model_name: str,
    model_path: Path,
    report_path: Path,
    test_size: float,
    seed: int,
) -> int:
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
    args = argparse.Namespace(
        features=features_path,
        task=task,
        model=model_name,
        output=model_path,
        report=report_path,
        test_size=test_size,
        seed=seed,
    )
    rows = load_feature_rows(features_path)
    x, y, feature_names = build_xy(rows, task)
    labels = sorted(set(y.tolist()))
    if len(labels) < 2:
        raise RuntimeError(f"Need at least two classes for task={task}, got {labels}")
    stratify = y if min(np.count_nonzero(y == label) for label in labels) >= 2 else None
    x_train, x_test, y_train, y_test = train_test_split(
        x,
        y,
        test_size=test_size,
        random_state=seed,
        stratify=stratify,
    )
    estimator = make_estimator(args, deps)
    estimator.fit(x_train, y_train)
    y_pred = estimator.predict(x_test)
    report_text = classification_report(y_test, y_pred, labels=labels, zero_division=0)
    confusion = confusion_matrix(y_test, y_pred, labels=labels)
    artifact = {
        "task": task,
        "model": model_name,
        "feature_names": feature_names,
        "labels": labels,
        "estimator": estimator,
    }
    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, model_path)
    write_train_report(report_path, args, feature_names, y_test, y_pred, report_text, confusion, labels)
    return len(y)


def evaluate_model_from_features(features_path: Path, model_path: Path, output_path: Path) -> int:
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
    artifact = joblib.load(model_path)
    if not isinstance(artifact, dict) or "estimator" not in artifact:
        raise RuntimeError(f"Unsupported model artifact: {model_path}")
    rows = load_feature_rows(features_path)
    x, y, _feature_names = build_xy(rows, str(artifact["task"]))
    y_pred = artifact["estimator"].predict(x)
    labels = list(artifact["labels"])
    report_text = classification_report(y, y_pred, labels=labels, zero_division=0)
    confusion = confusion_matrix(y, y_pred, labels=labels)
    write_eval_report(output_path, model_path, features_path, artifact, report_text, confusion, len(y))
    return len(y)


def run_experiment_pipeline(
    dataset_dir: str | Path,
    task: str,
    experiment_name: str = "",
    output_root: str | Path = Path("reports/experiments"),
    model_name: str = "random_forest",
    config_path: str | Path | None = None,
    test_size: float = 0.3,
    seed: int = 20260609,
    overwrite: bool = False,
    strict_training: bool = False,
) -> ExperimentResult:
    dataset_path = Path(dataset_dir)
    if model_name not in MODEL_CHOICES:
        raise ValueError(f"Unsupported model: {model_name}")
    name = experiment_name or default_experiment_name(dataset_path, task, model_name)
    experiment_dir = prepare_experiment_dir(Path(output_root), name, overwrite)
    validation_report = experiment_dir / "validation.md"
    features_csv = experiment_dir / "features.csv"
    model_path = experiment_dir / "model.joblib"
    train_report = experiment_dir / "train_report.md"
    eval_report = experiment_dir / "eval_report.md"
    comparison_report = experiment_dir / "baseline_vs_model.md"
    summary_report = experiment_dir / "summary.md"

    validate_dataset_to_report(dataset_path, validation_report)
    row_count = export_features_to_csv(
        dataset_path,
        Path(config_path) if config_path is not None else None,
        features_csv,
    )

    try:
        train_count = train_model_from_features(
            features_csv,
            task,
            model_name,
            model_path,
            train_report,
            test_size,
            seed,
        )
        eval_count = evaluate_model_from_features(features_csv, model_path, eval_report)
        compare_task(task, features_csv, model_path, comparison_report)
    except RuntimeError as exc:
        if strict_training:
            raise
        reason = str(exc)
        result = ExperimentResult(
            status="skipped_training",
            experiment_dir=experiment_dir,
            validation_report=validation_report,
            features_csv=features_csv,
            summary_report=summary_report,
            skipped_reason=reason,
        )
        write_summary(
            result,
            dataset_path=dataset_path,
            task=task,
            model_name=model_name,
            row_count=row_count,
            train_count=0,
            eval_count=0,
        )
        return result

    result = ExperimentResult(
        status="completed",
        experiment_dir=experiment_dir,
        validation_report=validation_report,
        features_csv=features_csv,
        model_path=model_path,
        train_report=train_report,
        eval_report=eval_report,
        comparison_report=comparison_report,
        summary_report=summary_report,
    )
    write_summary(
        result,
        dataset_path=dataset_path,
        task=task,
        model_name=model_name,
        row_count=row_count,
        train_count=train_count,
        eval_count=eval_count,
    )
    return result


def write_summary(
    result: ExperimentResult,
    dataset_path: Path,
    task: str,
    model_name: str,
    row_count: int,
    train_count: int,
    eval_count: int,
) -> None:
    if result.summary_report is None:
        return
    lines = [
        "# ISAC 识别实验闭环报告",
        "",
        f"- 实验状态: `{result.status}`",
        f"- 数据集目录: `{dataset_path}`",
        f"- 任务: `{task}`",
        f"- 模型: `{model_name}`",
        f"- 导出特征行数: `{row_count}`",
        f"- 训练有效样本数: `{train_count}`",
        f"- 评估有效样本数: `{eval_count}`",
        "",
        "## 输出文件",
        "",
        f"- 数据校验报告: `{result.validation_report}`",
        f"- 特征文件: `{result.features_csv}`",
    ]
    if result.model_path is not None:
        lines.extend(
            [
                f"- 模型文件: `{result.model_path}`",
                f"- 训练报告: `{result.train_report}`",
                f"- 评估报告: `{result.eval_report}`",
                f"- baseline 对比报告: `{result.comparison_report}`",
            ]
        )
    else:
        lines.extend(
            [
                "",
                "## 训练已跳过",
                "",
                f"- 原因: `{result.skipped_reason}`",
                "- 这通常说明当前数据集缺少该任务的有效标签，或只有一个类别。",
                "- validate/export 已完成，后续补充标签后可重新运行本脚本。",
            ]
        )
    lines.extend(
        [
            "",
            "## 注意",
            "",
            "- 合成数据和外部公开数据只用于工程链路验证或方法预研。",
            "- 真实天气/桥梁识别结论仍需要本地 ISAC 数据采集、标注和独立测试。",
        ]
    )
    result.summary_report.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    args = parse_args()
    result = run_experiment_pipeline(
        dataset_dir=args.dataset_dir,
        task=args.task,
        experiment_name=args.experiment_name,
        output_root=args.output_root,
        model_name=args.model,
        config_path=args.config,
        test_size=args.test_size,
        seed=args.seed,
        overwrite=args.overwrite,
        strict_training=args.strict_training,
    )
    print(f"experiment {result.status}: {result.experiment_dir}")
    if result.summary_report is not None:
        print(f"summary: {result.summary_report}")
    if result.skipped_reason:
        print(f"training skipped: {result.skipped_reason}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
