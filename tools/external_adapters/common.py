from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

import numpy as np


def load_matrix_file(path: str | Path, matrix_key: str = "matrix") -> np.ndarray:
    file_path = Path(path)
    loaded = np.load(file_path, allow_pickle=False)
    if isinstance(loaded, np.ndarray):
        return np.asarray(loaded)
    with loaded:
        if matrix_key in loaded.files:
            return np.asarray(loaded[matrix_key])
        if not loaded.files:
            raise ValueError(f"No arrays found in {file_path}")
        return np.asarray(loaded[loaded.files[0]])


def project_to_2d(
    array: np.ndarray,
    keep_axes: tuple[int, int] | None = None,
    reducer: str = "max",
) -> np.ndarray:
    matrix = np.asarray(array)
    if matrix.ndim == 2:
        return normalize_matrix_dtype(matrix)
    if matrix.ndim < 2:
        raise ValueError(f"Expected at least 2 dimensions, got shape={matrix.shape}")

    axes = keep_axes if keep_axes is not None else (matrix.ndim - 2, matrix.ndim - 1)
    axes = tuple(int(axis) if int(axis) >= 0 else matrix.ndim + int(axis) for axis in axes)
    if len(axes) != 2 or len(set(axes)) != 2:
        raise ValueError(f"keep_axes must contain exactly two different axes, got {keep_axes}")
    if any(axis < 0 or axis >= matrix.ndim for axis in axes):
        raise ValueError(f"keep_axes out of range for shape={matrix.shape}: {keep_axes}")

    reduce_axes = tuple(axis for axis in range(matrix.ndim) if axis not in axes)
    working = np.abs(matrix) if np.iscomplexobj(matrix) else matrix
    if reducer == "max":
        projected = np.max(working, axis=reduce_axes)
    elif reducer == "sum":
        projected = np.sum(working, axis=reduce_axes)
    elif reducer == "mean":
        projected = np.mean(working, axis=reduce_axes)
    else:
        raise ValueError(f"Unsupported reducer: {reducer}")

    if axes != tuple(sorted(axes)):
        projected = np.swapaxes(projected, 0, 1)
    return normalize_matrix_dtype(np.asarray(projected))


def normalize_matrix_dtype(matrix: np.ndarray) -> np.ndarray:
    if np.iscomplexobj(matrix):
        return np.asarray(matrix, dtype=np.complex64)
    return np.asarray(matrix, dtype=np.float32)


def discover_matrix_files(input_dir: str | Path) -> list[Path]:
    root = Path(input_dir)
    files = [
        *root.glob("*.npy"),
        *root.glob("*.npz"),
    ]
    return sorted(path for path in files if path.is_file())


def write_json(path: str | Path, value: dict[str, Any]) -> None:
    file_path = Path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def append_jsonl(path: str | Path, rows: Iterable[dict[str, Any]]) -> None:
    file_path = Path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    with file_path.open("a", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
