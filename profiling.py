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


import time

from collections.abc import Generator
from contextlib import contextmanager


MILLISECONDS_PER_SECOND = 1000.0
KILOBYTES_PER_MEGABYTE = 1024.0

# On Linux, the `VmHWM` line of this file is the process's peak resident memory, in kilobytes.
_PEAK_MEMORY_FILE = "/proc/self/status"
_PEAK_MEMORY_FIELD = "VmHWM:"


# The times of every call with the same label are added together, so a phase that runs
# once per object reports its total for all objects, along with the number of calls.
class Profile:
    def __init__(self) -> None:
        self.phases: dict[str, tuple[float, int]] = {}
        self.started_at = time.perf_counter()

    @contextmanager
    def phase(self, label: str) -> Generator[None]:
        started_at = time.perf_counter()

        try:
            yield
        finally:
            self._record(label, (time.perf_counter() - started_at) * MILLISECONDS_PER_SECOND)

    def elapsed_milliseconds(self) -> float:
        return (time.perf_counter() - self.started_at) * MILLISECONDS_PER_SECOND

    def _record(self, label: str, milliseconds: float) -> None:
        total, calls = self.phases.get(label, (0.0, 0))
        self.phases[label] = (total + milliseconds, calls + 1)


# This is the most memory the process has used at any one time.
# Only Linux reports it, so the result is `None` on other systems.
def peak_memory_megabytes() -> float | None:
    try:
        with open(_PEAK_MEMORY_FILE, encoding="utf-8") as status:
            for line in status:
                if line.startswith(_PEAK_MEMORY_FIELD):
                    return float(line.split()[1]) / KILOBYTES_PER_MEGABYTE
    except (OSError, ValueError, IndexError):
        return None

    return None
