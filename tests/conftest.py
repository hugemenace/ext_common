#  ██████╗ ██████╗ ███╗   ███╗███╗   ███╗ ██████╗ ███╗   ██╗
# ██╔════╝██╔═══██╗████╗ ████║████╗ ████║██╔═══██╗████╗  ██║
# ██║     ██║   ██║██╔████╔██║██╔████╔██║██║   ██║██╔██╗ ██║
# ██║     ██║   ██║██║╚██╔╝██║██║╚██╔╝██║██║   ██║██║╚██╗██║
# ╚██████╗╚██████╔╝██║ ╚═╝ ██║██║ ╚═╝ ██║╚██████╔╝██║ ╚████║
#  ╚═════╝ ╚═════╝ ╚═╝     ╚═╝╚═╝     ╚═╝ ╚═════╝ ╚═╝  ╚═══╝
# Extension Common: Shared runtime code for Huge Menace's Blender extensions
# Copyright (C) 2026 Tristan S. & Ian J. (Huge Menace)
# ~~~


import json
import pytest
import threading

from typing import Any
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


REJECTED_PATH = "/reject"


# A stand-in for the usage stats service. It records every beacon, and answers
# 400 to a beacon sent to `REJECTED_PATH`, as the service does to one it rejects.
class Service:
    def __init__(self) -> None:
        self.status = 204
        self.received: list[dict[str, Any]] = []
        self.content_types: list[str] = []
        self.url = ""


@pytest.fixture
def service() -> Iterator[Service]:
    recorder = Service()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers["Content-Length"])
            recorder.received.append(json.loads(self.rfile.read(length)))
            recorder.content_types.append(self.headers["Content-Type"])
            self.send_response(400 if self.path == REJECTED_PATH else recorder.status)
            self.end_headers()

        def log_message(self, format: str, *args: Any) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    recorder.url = f"http://127.0.0.1:{server.server_address[1]}"

    yield recorder

    server.shutdown()
    server.server_close()
