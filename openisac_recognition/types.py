from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import numpy as np


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class RecognitionFrame:
    frame_id: int
    matrix: np.ndarray
    runtime_params: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)
    channel_id: int = 0
    mode: str = "mono"
    timestamp: str = field(default_factory=utc_now_iso)
    source_addr: tuple[str, int] | None = None


@dataclass
class TaskPrediction:
    task: str
    label: str
    confidence: float
    model_type: str = "unknown"
    details: dict[str, Any] = field(default_factory=dict)
    objects: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class RecognitionResult:
    frame_id: int
    timestamp: str
    channel_id: int
    mode: str
    features: dict[str, float]
    predictions: dict[str, TaskPrediction]


def to_jsonable(value: Any) -> Any:
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, TaskPrediction):
        return {
            "task": value.task,
            "label": value.label,
            "confidence": float(value.confidence),
            "model_type": value.model_type,
            "details": to_jsonable(value.details),
            "objects": to_jsonable(value.objects),
        }
    if isinstance(value, RecognitionResult):
        return {
            "frame_id": int(value.frame_id),
            "timestamp": value.timestamp,
            "channel_id": int(value.channel_id),
            "mode": value.mode,
            "features": to_jsonable(value.features),
            "predictions": {
                name: to_jsonable(pred)
                for name, pred in value.predictions.items()
            },
        }
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(v) for v in value]
    return value
