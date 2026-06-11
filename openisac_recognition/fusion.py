from __future__ import annotations

from collections import Counter, defaultdict, deque

from .types import TaskPrediction


class TemporalFusion:
    def __init__(self, window_frames: int = 8) -> None:
        self.window_frames = max(1, int(window_frames))
        self._history: dict[str, deque[TaskPrediction]] = defaultdict(
            lambda: deque(maxlen=self.window_frames)
        )

    def update(self, prediction: TaskPrediction) -> TaskPrediction:
        history = self._history[prediction.task]
        history.append(prediction)
        labels = [item.label for item in history]
        label, count = Counter(labels).most_common(1)[0]
        matching = [item for item in history if item.label == label]
        confidence = sum(item.confidence for item in matching) / max(1, len(matching))
        fused = TaskPrediction(
            task=prediction.task,
            label=label,
            confidence=float(confidence * (count / len(history))),
            model_type=prediction.model_type,
            details=dict(prediction.details),
            objects=list(prediction.objects),
        )
        fused.details["fusion_window"] = len(history)
        fused.details["raw_label"] = prediction.label
        fused.details["raw_confidence"] = prediction.confidence
        return fused
