from __future__ import annotations

import socket
import time
from collections.abc import Iterator
from typing import Any

from .protocol_adapter import ProtocolAdapter, build_params_request
from .types import RecognitionFrame


class RecognitionReceiver:
    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.mode = str(config.get("mode", "mono"))
        self.bind_ip = str(config.get("bind_ip", "0.0.0.0"))
        self.sensing_port = int(config.get("sensing_port", 8888))
        self.control_host = str(config.get("control_host", "127.0.0.1"))
        self.control_port = int(config.get("control_port", 9999))
        self.socket_timeout_s = float(config.get("socket_timeout_s", 0.5))
        self.params_request_interval_s = float(config.get("params_request_interval_s", 1.0))
        self.request_runtime_params = bool(config.get("request_runtime_params", True))
        self.adapter = ProtocolAdapter(mode=self.mode)

    def iter_frames(self, max_frames: int | None = None) -> Iterator[RecognitionFrame]:
        received_frames = 0
        data_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        data_sock.settimeout(self.socket_timeout_s)
        try:
            data_sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 8 * 1024 * 1024)
        except Exception:
            pass
        data_sock.bind((self.bind_ip, self.sensing_port))

        control_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        next_params_request = 0.0
        try:
            while max_frames is None or received_frames < max_frames:
                now = time.time()
                if self.request_runtime_params and now >= next_params_request:
                    self.send_params_request(control_sock)
                    next_params_request = now + max(0.1, self.params_request_interval_s)

                try:
                    datagram, addr = data_sock.recvfrom(65536)
                except socket.timeout:
                    continue
                frames = self.adapter.observe_datagram(datagram, addr)
                for frame in frames:
                    received_frames += 1
                    yield frame
                    if max_frames is not None and received_frames >= max_frames:
                        break
        finally:
            data_sock.close()
            control_sock.close()

    def send_params_request(self, sock: socket.socket | None = None) -> None:
        owns_sock = sock is None
        if sock is None:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.sendto(build_params_request(0), (self.control_host, self.control_port))
        finally:
            if owns_sock:
                sock.close()
