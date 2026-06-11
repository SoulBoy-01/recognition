from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from .types import RecognitionResult, to_jsonable


class ConsoleOutput:
    def __init__(self, every_n: int = 1) -> None:
        self.every_n = max(1, int(every_n))
        self._count = 0

    def write(self, result: RecognitionResult) -> None:
        self._count += 1
        if (self._count % self.every_n) != 0:
            return
        preds = ", ".join(
            f"{name}={pred.label}:{pred.confidence:.2f}"
            for name, pred in result.predictions.items()
        )
        print(
            f"frame={result.frame_id} ch={result.channel_id} "
            f"mode={result.mode} {preds}"
        )


class LatestJsonOutput:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def write(self, result: RecognitionResult) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(to_jsonable(result), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


class JsonlOutput:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, result: RecognitionResult) -> None:
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(to_jsonable(result), ensure_ascii=False) + "\n")


class MultiOutput:
    def __init__(self, outputs: Iterable[object]) -> None:
        self.outputs = list(outputs)

    def write(self, result: RecognitionResult) -> None:
        for output in self.outputs:
            output.write(result)


def build_outputs(config: dict, print_every: int = 1) -> MultiOutput:
    outputs = []
    if config.get("console", True):
        outputs.append(ConsoleOutput(print_every))
    latest = str(config.get("json_latest", "") or "").strip()
    if latest:
        outputs.append(LatestJsonOutput(latest))
    jsonl = str(config.get("jsonl", "") or "").strip()
    if jsonl:
        outputs.append(JsonlOutput(jsonl))
    return MultiOutput(outputs)
