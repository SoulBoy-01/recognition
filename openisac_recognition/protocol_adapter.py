from __future__ import annotations

from dataclasses import fields
import os
from pathlib import Path
import struct
import sys
from typing import Any

import numpy as np

from .types import RecognitionFrame


def _candidate_openisac_script_dirs() -> list[Path]:
    recognition_root = Path(__file__).resolve().parents[1]
    candidates: list[Path] = []
    env_root = os.environ.get("OPENISAC_ROOT", "").strip()
    if env_root:
        candidates.append(Path(env_root) / "scripts")
    candidates.extend([
        recognition_root.parent / "OpenISAC" / "scripts",
        recognition_root.parent / "scripts",
        recognition_root / "scripts",
    ])
    return candidates


def _configure_openisac_scripts_path() -> Path:
    for scripts_dir in _candidate_openisac_script_dirs():
        protocol_path = scripts_dir / "sensing_runtime_protocol.py"
        if protocol_path.exists():
            resolved = scripts_dir.resolve()
            if str(resolved) not in sys.path:
                sys.path.insert(0, str(resolved))
            return resolved
    searched = "\n".join(f"  - {path}" for path in _candidate_openisac_script_dirs())
    raise ModuleNotFoundError(
        "Cannot locate OpenISAC scripts/sensing_runtime_protocol.py. "
        "Set OPENISAC_ROOT to the OpenISAC repository root.\n"
        f"Searched:\n{searched}"
    )


SCRIPTS_DIR = _configure_openisac_scripts_path()

import sensing_runtime_protocol as sensing_proto  # noqa: E402


CHUNK_HEADER_STRUCT = struct.Struct("!III")
METADATA_CHUNK_FLAG = 0x80000000


class ChunkAssembler:
    def __init__(self, pending_limit: int = 64) -> None:
        self.pending_limit = int(pending_limit)
        self._pending: dict[
            tuple[bool, int, int],
            list[bytes | None],
        ] = {}

    def ingest(self, datagram: bytes) -> list[tuple[int, bytes, bool]]:
        if len(datagram) < CHUNK_HEADER_STRUCT.size:
            return []
        frame_id, total_chunks_field, chunk_id = CHUNK_HEADER_STRUCT.unpack_from(datagram)
        is_metadata = bool(total_chunks_field & METADATA_CHUNK_FLAG)
        total_chunks = int(total_chunks_field & ~METADATA_CHUNK_FLAG)
        if total_chunks <= 0 or chunk_id >= total_chunks:
            return []
        payload = datagram[CHUNK_HEADER_STRUCT.size:]
        key = (is_metadata, int(frame_id), total_chunks)
        chunks = self._pending.get(key)
        if chunks is None:
            if len(self._pending) >= self.pending_limit:
                oldest = next(iter(self._pending))
                del self._pending[oldest]
            chunks = [None] * total_chunks
            self._pending[key] = chunks
        chunks[int(chunk_id)] = payload
        if any(part is None for part in chunks):
            return []
        assembled = b"".join(part for part in chunks if part is not None)
        del self._pending[key]
        return [(int(frame_id), assembled, is_metadata)]


def params_to_dict(params: Any) -> dict[str, Any]:
    return {field.name: getattr(params, field.name) for field in fields(params)}


def metadata_to_dict(metadata: Any) -> dict[str, Any]:
    if metadata is None:
        return {}
    return {
        "frame_id": int(getattr(metadata, "frame_id", -1)),
        "cfar_points": np.asarray(getattr(metadata, "cfar_points", np.empty((0, 2), dtype=np.int32))),
        "cfar_hits": int(getattr(metadata, "cfar_hits", 0)),
        "cfar_shown_hits": int(getattr(metadata, "cfar_shown_hits", 0)),
        "cfar_stats": dict(getattr(metadata, "cfar_stats", {}) or {}),
        "target_clusters": list(getattr(metadata, "target_clusters", []) or []),
        "md_spectrum": getattr(metadata, "md_spectrum", None),
        "md_extent": getattr(metadata, "md_extent", None),
    }


class ProtocolAdapter:
    def __init__(self, mode: str = "mono") -> None:
        self.mode = mode
        self.runtime_params = sensing_proto.ViewerRuntimeParams()
        self.assembler = ChunkAssembler()
        self.metadata_cache: dict[int, dict[int, dict[str, Any]]] = {}
        self.last_sender: tuple[str, int] | None = None

    def observe_datagram(
        self,
        datagram: bytes,
        addr: tuple[str, int] | None = None,
    ) -> list[RecognitionFrame]:
        if addr is not None:
            self.last_sender = addr
        if len(datagram) >= 8 and datagram[:4] == sensing_proto.CTRL_HEADER:
            command = datagram[4:8]
            if command == sensing_proto.PARAMS_COMMAND:
                params = sensing_proto.parse_params_packet(datagram)
                if params is not None:
                    self.runtime_params = params
            return []

        frames: list[RecognitionFrame] = []
        for frame_hint, payload, is_metadata in self.assembler.ingest(datagram):
            if is_metadata:
                self._store_metadata_payload(frame_hint, payload)
            else:
                frames.extend(self._decode_sensing_payload(frame_hint, payload, addr))
        return frames

    def _store_metadata_payload(self, frame_hint: int, payload: bytes) -> None:
        if len(payload) >= 4 and payload[:4] == b"ASM1":
            frame_id, decoded = sensing_proto.decode_aggregate_sensing_metadata_payload(payload)
            self.metadata_cache[int(frame_id)] = {
                int(ch_id): metadata_to_dict(meta)
                for ch_id, meta in decoded
            }
            return
        if len(payload) >= 4 and payload[:4] == b"SMD1":
            metadata = sensing_proto.decode_sensing_metadata_payload(payload)
            self.metadata_cache[int(metadata.frame_id)] = {0: metadata_to_dict(metadata)}
            return
        self.metadata_cache.setdefault(int(frame_hint), {})

    def _decode_sensing_payload(
        self,
        frame_hint: int,
        payload: bytes,
        addr: tuple[str, int] | None,
    ) -> list[RecognitionFrame]:
        params_dict = params_to_dict(self.runtime_params)
        if len(payload) >= 4 and struct.unpack("!I", payload[:4])[0] == sensing_proto.AGGREGATE_MAGIC_VERSION:
            frame_id, decoded_frames = sensing_proto.decode_aggregate_sensing_payload(
                frame_hint,
                payload,
                self.runtime_params,
            )
            metadata_by_channel = self.metadata_cache.get(int(frame_id), {})
            return [
                RecognitionFrame(
                    frame_id=int(decoded.frame_id),
                    matrix=np.asarray(decoded.matrix),
                    runtime_params=params_dict,
                    metadata=metadata_by_channel.get(int(ch_id), {}),
                    channel_id=int(ch_id),
                    mode=self.mode,
                    source_addr=addr,
                )
                for ch_id, decoded in decoded_frames
            ]

        decoded = sensing_proto.decode_sensing_payload(frame_hint, payload, self.runtime_params)
        metadata_by_channel = self.metadata_cache.get(int(decoded.frame_id), {})
        return [
            RecognitionFrame(
                frame_id=int(decoded.frame_id),
                matrix=np.asarray(decoded.matrix),
                runtime_params=params_dict,
                metadata=metadata_by_channel.get(0, {}),
                channel_id=0,
                mode=self.mode,
                source_addr=addr,
            )
        ]


def build_params_request(value: int = 0) -> bytes:
    return sensing_proto.build_params_request(value)
