#
#     ▗ ▐▖  ▂▏  ▃▅ ▄▇▛▀▔
#    ▕█▁█▏▟▘▓▌▗▓▀▁ █▙▅▏
#    ▟█▜▓▕█▕█▘▓▘▝▒▏█▒▃▄▖ ▂           ▁  ▂▂▃▅▆▇▛
#    ▟▌▟▌▕█▓▀ ▜▅▆▛ ▀▀▔▔ ▟▓▏  ▅▅   ▄▇█▓▀▐██▛▀▀▔
#    ▔▏▓▘▕▃   ▁▂▂▄▄ ▃  ▗█▛  ▟█▓ ▕██▀▔  ▓█▂▃▖
#   ▗▆▖  ▓█▏▗▇█▒▛▀▔▐█▙ ▟▓▏ ▟█▜█▂▟█▏    ██▀▀▔
#   ███▏▟██▏▟█▒▂▂  ▓██▌█▛▗▆███▒▛▜█▄▂▂▃▃█▙▄▄▄▄▏
#  ▗██▒▓███▏██▓▛▘ ▕█████▌▐█▀▔▐█▙ ▀▜▓▛▀▔▀▀▀▀▔▔
#  ▟█▘██▛▓█▏█▙▂▂▃▃▕██░██▏▝▘  ▕██
#  █▌ ▝▘ ██▏▜▛▛▀▀▔ ▔▔ ▐█▏
#  ▝▏    ▜█▖
#        ▝█▏
#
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
FAILING_PATH = "/fail"
REDIRECTED_PATH = "/redirect"
STATUSES = {REJECTED_PATH: 400, FAILING_PATH: 500, REDIRECTED_PATH: 302}


# A stand-in for the usage stats service. It records every beacon, and answers 400 to a beacon sent to `REJECTED_PATH`,
# as the service does to one it rejects. `FAILING_PATH` answers 500, and `REDIRECTED_PATH` redirects to a sign-in page.
class Service:
    def __init__(self) -> None:
        self.status = 204
        self.received: list[dict[str, Any]] = []
        self.content_types: list[str] = []
        self.paths: list[str] = []
        self.url = ""


@pytest.fixture
def service() -> Iterator[Service]:
    recorder = Service()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers["Content-Length"])
            recorder.received.append(json.loads(self.rfile.read(length)))
            recorder.content_types.append(self.headers["Content-Type"])
            recorder.paths.append(self.path)
            self.send_response(STATUSES.get(self.path, recorder.status))

            if self.path == REDIRECTED_PATH:
                self.send_header("Location", "/sign-in")

            self.end_headers()

        def do_GET(self) -> None:
            recorder.paths.append(self.path)
            self.send_response(200)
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
