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
import time
import threading
import urllib.error
import urllib.request

from enum import Enum
from typing import Any
from pathlib import Path
from http import HTTPStatus
from dataclasses import dataclass
from collections.abc import Callable

from .host import log


STATE_NAME = "usage_stats.json"
STAGING_STATE_NAME = "usage_stats_staging.json"
VERSIONS_KEY = "reported_versions"
LAST_VERSION_KEY = "reported_version"
SAVED_AT_KEY = "saved_at"
COUNTS_KEY = "counts"
TEMPORARY_SUFFIX = ".tmp"

# Counts are only sent hourly, so a session that ends leaves its last counts for
# the next session to send. If those counts are older than this, they are dropped.
STALE_AFTER = 24 * 60 * 60

# The service writes one row for each name in a beacon, and accepts at most 200 names in one beacon.
MAX_NAMES_PER_BEACON = 200

# The service answers these to a beacon it will never accept. Cloudflare, in front of the
# service, can answer another 4xx, such as 403 or 429, to a beacon the service would accept.
REJECTED_STATUSES = frozenset({
    HTTPStatus.BAD_REQUEST, HTTPStatus.REQUEST_ENTITY_TOO_LARGE, HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
})

SEND_TIMEOUT = 10
USER_AGENT = "hugemenace-ext-common"


class Outcome(Enum):
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    FAILED = "failed"


@dataclass(frozen=True)
class Build:
    addon: str
    version: str
    blender: str
    os: str


# Two Blender sessions can share the file, so every change reads the file, applies the change and writes it back
# while holding the lock. A send finishes on another thread, so the changes it makes afterwards take the lock too.
class UsageState:
    def __init__(self, path: Path, clock: Callable[[], float] = time.time) -> None:
        self.path = path
        self.clock = clock
        self._lock = threading.Lock()

    def reported_versions(self) -> list[str]:
        with self._lock:
            return _reported_versions(self._read())

    # Two sessions running different versions can share the file, so each version is reported once.
    # Otherwise, each session would find the other's version in the file every hour and report its own
    # again. Earlier releases read only `reported_version`, so it is kept as the last version reported.
    def add_reported_version(self, version: str) -> None:
        with self._lock:
            data = self._read()
            versions = _reported_versions(data)

            if version in versions:
                return

            data[VERSIONS_KEY] = [*versions, version]
            data[LAST_VERSION_KEY] = version
            self._write(data)

    def add(self, name: str) -> None:
        self.restore({name: 1})

    def counts(self) -> dict[str, int]:
        with self._lock:
            return _counts(self._read())

    def claim(self, limit: int = MAX_NAMES_PER_BEACON) -> dict[str, int]:
        with self._lock:
            data = self._read()
            counts = _counts(data)
            claimed = dict(list(counts.items())[:limit])
            data[COUNTS_KEY] = {name: count for name, count in counts.items() if name not in claimed}
            self._write(data)

        return claimed

    def restore(self, counts: dict[str, int]) -> None:
        with self._lock:
            data = self._read()
            merged = _counts(data)

            for name, count in counts.items():
                merged[name] = merged.get(name, 0) + count

            data[COUNTS_KEY] = merged
            data[SAVED_AT_KEY] = int(self.clock())
            self._write(data)

    def clear(self) -> None:
        with self._lock:
            data = self._read()
            data[COUNTS_KEY] = {}
            self._write(data)

    def drop_stale(self) -> None:
        with self._lock:
            data = self._read()
            saved_at = data.get(SAVED_AT_KEY)

            if isinstance(saved_at, int) and self.clock() - saved_at < STALE_AFTER:
                return

            data[COUNTS_KEY] = {}
            self._write(data)

    def _read(self) -> dict[str, Any]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as error:
            log(f"Couldn't read {self.path}: {error}")

            return {}

        return data if isinstance(data, dict) else {}

    # The data is written to a temporary file that then replaces the
    # real one, so a crash part way through leaves the old file intact.
    def _write(self, data: dict[str, Any]) -> None:
        temporary = self.path.with_name(self.path.name + TEMPORARY_SUFFIX)

        try:
            temporary.write_text(json.dumps(data), encoding="utf-8")
            temporary.replace(self.path)
        except OSError as error:
            log(f"Couldn't save {self.path}: {error}")


def install_beacon(build: Build, previous_version: str | None) -> dict[str, Any]:
    return {"event": "install", **_fields(build), "previous_version": previous_version}


def usage_beacon(build: Build, counts: dict[str, int]) -> dict[str, Any]:
    return {"event": "usage", **_fields(build), "counts": counts}


# Sending can fail for many reasons, and none of them may reach the user, so every failure
# is reported as an `Outcome`. A beacon the service will never accept is `REJECTED`, and any
# other failure is `FAILED`, to be sent again. A redirect is not followed, because a sign-in
# page in front of the service would answer 200 to a beacon the service never received.
def send(url: str, beacon: dict[str, Any], timeout: float = SEND_TIMEOUT) -> Outcome:
    body = json.dumps(beacon).encode("utf-8")
    headers = {"Content-Type": "application/json", "User-Agent": USER_AGENT}

    try:
        request = urllib.request.Request(url, data=body, headers=headers, method="POST")

        # Building an opener loads the system's certificates, so it is built here, on the thread that sends the beacon.
        with urllib.request.build_opener(_NoRedirect).open(request, timeout=timeout) as response:
            status: int = response.status
    except urllib.error.HTTPError as error:
        status = error.code
        error.close()
    except (OSError, ValueError):
        return Outcome.FAILED

    if 200 <= status < 300:
        return Outcome.ACCEPTED

    return Outcome.REJECTED if status in REJECTED_STATUSES else Outcome.FAILED


def send_in_background(url: str, beacon: dict[str, Any], done: Callable[[Outcome], None]) -> None:
    thread = threading.Thread(target=lambda: done(send(url, beacon)), daemon=True)
    thread.start()


def _fields(build: Build) -> dict[str, str]:
    return {"addon": build.addon, "version": build.version, "blender": build.blender, "os": build.os}


# A file written by an earlier release has only `reported_version`, so it is read as a list of that one version.
def _reported_versions(data: dict[str, Any]) -> list[str]:
    versions = data.get(VERSIONS_KEY)

    if isinstance(versions, list):
        return [version for version in versions if isinstance(version, str)]

    version = data.get(LAST_VERSION_KEY)

    return [version] if isinstance(version, str) else []


def _counts(data: dict[str, Any]) -> dict[str, int]:
    counts = data.get(COUNTS_KEY)

    if not isinstance(counts, dict):
        return {}

    return {name: count for name, count in counts.items() if isinstance(name, str) and _is_count(count)}


def _is_count(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None
