from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .types import RecognitionFrame, RecognitionResult, to_jsonable


class DatasetRecorder:
    def __init__(self, output_dir: str | Path, save_every_n_frames: int = 1) -> None:
        self.output_dir = Path(output_dir)
        self.frames_dir = self.output_dir / "frames"
        self.save_every_n_frames = max(1, int(save_every_n_frames))
        self._count = 0
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.frames_dir.mkdir(parents=True, exist_ok=True)

    def save(self, frame: RecognitionFrame, result: RecognitionResult | None = None) -> Path | None:
        self._count += 1
        if (self._count % self.save_every_n_frames) != 0:
            return None
        stem = f"frame_{frame.frame_id:010d}_ch{frame.channel_id}"
        frame_path = self.frames_dir / f"{stem}.npz"
        np.savez_compressed(
            frame_path,
            matrix=frame.matrix,
            frame_id=np.asarray([frame.frame_id], dtype=np.int64),
            channel_id=np.asarray([frame.channel_id], dtype=np.int32),
        )
        manifest_path = self.output_dir / "manifest.jsonl"
        row = {
            "frame_path": str(frame_path.relative_to(self.output_dir)),
            "frame_id": frame.frame_id,
            "channel_id": frame.channel_id,
            "mode": frame.mode,
            "timestamp": frame.timestamp,
            "runtime_params": to_jsonable(frame.runtime_params),
            "metadata": to_jsonable(frame.metadata),
            "result": to_jsonable(result) if result is not None else None,
        }
        with manifest_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        return frame_path
