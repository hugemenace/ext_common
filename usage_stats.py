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


import bpy
import platform

from typing import Any
from pathlib import Path
from bpy.props import BoolProperty
from collections.abc import Callable
from bpy.types import Menu, Context, Operator, AddonPreferences

from .host import Host, package
from .usage_state import (
    STATE_NAME, STAGING_STATE_NAME, Build, Outcome, UsageState, send_in_background, usage_beacon, install_beacon,
)


PRODUCTION_ENDPOINT = "https://telemetry.hugemenace.co/extensions/v1/beacon"
STAGING_ENDPOINT = "https://telemetry-staging.hugemenace.co/extensions/v1/beacon"

PREFERENCE = "send_usage_stats"
DESCRIPTION = (
    "Send anonymous usage data to help improve the extension. This includes the extension version, Blender version, "
    "operating system, and how often this extension’s tools and menus are used. No personally identifying "
    "information is sent"
)
OPT_OUT = "count_usage"
COUNTED = "_usage_counted"
WRAPPED = "_usage_wrapped"

# The first send waits until Blender has finished starting, and later sends follow at this interval.
STARTUP_DELAY = 5.0
SEND_INTERVAL = 60.0 * 60.0

_host: Host | None = None
_state: UsageState | None = None

# A send finishes on another thread, so the tests replace this with a send that finishes before it returns.
_send: Callable[[str, dict[str, Any], Callable[[Outcome], None]], None] = send_in_background


def _on_toggle(preferences: AddonPreferences, context: Context) -> None:
    if _state is not None and not getattr(preferences, PREFERENCE, True):
        _state.clear()


# An extension's preferences class inherits this to offer the setting, and nothing is counted or sent without it.
class UsageStatsPreferences:
    send_usage_stats: BoolProperty(
        name="Send anonymous usage stats", description=DESCRIPTION, default=True, update=_on_toggle,
    )


def start(host: Host) -> None:
    global _host, _state

    if _in_background() or not _packaged(host):
        return

    _host = host

    # A prerelease has the same version as the stable release it leads up to. Staging keeps its own file, so a
    # version reported to staging is still reported to production, and counts are never sent to the wrong service.
    name = STATE_NAME if host.metadata["formal_release"] else STAGING_STATE_NAME
    _state = UsageState(Path(bpy.utils.extension_path_user(package(), create=True)) / name)
    _wrap_operators()
    bpy.app.timers.register(_send_at_startup, first_interval=STARTUP_DELAY, persistent=True)
    bpy.app.timers.register(_send_hourly, first_interval=SEND_INTERVAL, persistent=True)


def stop() -> None:
    global _host, _state

    for timer in (_send_at_startup, _send_hourly):
        if bpy.app.timers.is_registered(timer):
            bpy.app.timers.unregister(timer)

    _host = None
    _state = None


# An extension's own operator that opens one of its menus calls this, and opts out of being counted
# itself. The operator takes any menu's name, so a menu the extension does not register is not counted.
def count_menu(name: str) -> None:
    if _state is not None and _counting() and _is_own_menu(name):
        _state.add(name)


def _is_own_menu(name: str) -> bool:
    cls = getattr(bpy.types, name, None)

    return isinstance(cls, type) and issubclass(cls, Menu) and cls.__module__.startswith(f"{package()}.")


def _in_background() -> bool:
    return bpy.app.background


# A packaged build has its commit hash stamped into `METADATA`, so a working copy sends nothing.
def _packaged(host: Host) -> bool:
    return host.metadata["hash"] is not None


# Only CI marks a stable release as a formal release. Every other packaged build, such as a prerelease
# or a zip built locally, sends to staging, so testing never adds to the production numbers.
def _endpoint(host: Host) -> str:
    return PRODUCTION_ENDPOINT if host.metadata["formal_release"] else STAGING_ENDPOINT


def _counting() -> bool:
    preferences = bpy.context.preferences

    if preferences is None:
        return False

    addon = preferences.addons.get(package())

    return addon is not None and bool(getattr(addon.preferences, PREFERENCE, False))


def _sending() -> bool:
    return _counting() and bpy.app.online_access


def _build(host: Host) -> Build:
    version = ".".join(str(part) for part in host.metadata["version"])
    blender = ".".join(str(part) for part in bpy.app.version)

    return Build(package().rpartition(".")[2], version, blender, platform.system())


# Counts saved by a session that ended without sending them are dropped once they are stale. If the running
# version has not been reported yet, the saved counts are from an earlier version, so they are dropped too.
def _send_at_startup() -> None:
    if _state is None:
        return None

    _state.drop_stale()

    if _host is not None and _build(_host).version not in _state.reported_versions():
        _state.clear()

    _send_pending()

    return None


def _send_hourly() -> float | None:
    if _state is None:
        return None

    _send_pending()

    return SEND_INTERVAL


# Each version's install beacon is sent until the service accepts it, so a failed send is tried again later. Counts
# are taken out of the file while they are sent, so another Blender session cannot send them too. If the send fails,
# they are put back, but if the service rejects them, they are dropped, because the service would reject them again.
def _send_pending() -> None:
    state, host = _state, _host

    if state is None or host is None or not _sending():
        return

    build = _build(host)
    reported = state.reported_versions()

    if build.version not in reported:
        def installed(outcome: Outcome) -> None:
            if outcome is Outcome.ACCEPTED:
                state.add_reported_version(build.version)

        _send(_endpoint(host), install_beacon(build, reported[-1] if reported else None), installed)

    counts = state.claim()

    if not counts:
        return

    def sent(outcome: Outcome) -> None:
        if outcome is Outcome.FAILED:
            state.restore(counts)

    _send(_endpoint(host), usage_beacon(build, counts), sent)


# Blender passes an operator method its arguments by the number of parameters the
# function declares, so each wrapper declares the same parameters as the method it wraps.
def _wrap_operators() -> None:
    prefix = f"{package()}."

    for cls in _operator_classes():
        if not cls.__module__.startswith(prefix) or not cls.is_registered or not getattr(cls, OPT_OUT, True):
            continue

        for method in ("execute", "invoke", "modal"):
            original = getattr(cls, method, None)

            if original is not None and not getattr(original, WRAPPED, False):
                setattr(cls, method, _wrapped(cls, method, original))


# A class can inherit from several subclasses of `Operator`, so each class is listed once.
def _operator_classes() -> list[type[Operator]]:
    classes: list[type[Operator]] = []
    seen: set[type[Operator]] = set()
    pending = Operator.__subclasses__()

    while pending:
        cls = pending.pop()

        if cls in seen:
            continue

        seen.add(cls)
        classes.append(cls)
        pending.extend(cls.__subclasses__())

    return classes


def _wrapped(cls: type, method: str, original: Callable[..., Any]) -> Callable[..., Any]:
    idname: str = getattr(cls, "bl_idname", cls.__name__)

    if method == "execute":
        def execute(self: Operator, context: Context) -> Any:
            return _counted(self, idname, original(self, context))

        wrapper: Callable[..., Any] = execute
    else:
        def with_event(self: Operator, context: Context, event: Any) -> Any:
            return _counted(self, idname, original(self, context, event))

        wrapper = with_event

    setattr(wrapper, WRAPPED, True)

    return wrapper


# An operator's `invoke` often calls its `execute`, and a modal operator finishes in `modal`
# after `invoke`. The instance is marked once it is counted, so each run is counted once.
def _counted(operator: Operator, idname: str, result: Any) -> Any:
    if "FINISHED" not in result or getattr(operator, COUNTED, False) or _state is None or not _counting():
        return result

    setattr(operator, COUNTED, True)
    _state.add(idname)

    return result
