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


import tomllib

from pathlib import Path
from types import ModuleType
from bpy.props import EnumProperty
from typing import Any, Protocol, NamedTuple
from bpy.types import Context, UILayout, AddonPreferences
from collections.abc import Callable, Iterable, Sequence, Container

from .native import binary_path
from .host import Host, Icon, log, root
from . import keymaps, bootstrap, usage_stats


TAB_PROPERTY = "tab"
MANIFEST_NAME = "blender_manifest.toml"

RESTART_MESSAGE = "A new version was installed. Restart Blender to finish loading it."
RELOAD_MESSAGE = "Some settings take effect once scripts are reloaded or Blender restarts."

NATIVE_LOADED = "Native module loaded — v{version}"
NATIVE_MISSING = "{name}'s native module failed to load — {unavailable} until it does."

# The manifest names a license by its SPDX identifier.
SPDX_PREFIX = "SPDX:"
LICENSE_NAMES = {"GPL-3.0-or-later": "GNU General Public License v3.0 or later"}

DISCORD_URL = "https://www.hugemenace.co/discord"
YOUTUBE_URL = "https://www.hugemenace.co/youtube"
PATREON_URL = "https://www.hugemenace.co/patreon"

PATREON_MESSAGE = (
    "Love {name} and the other tools and content we share?",
    "Consider joining us on Patreon — it helps support the work behind it all.",
)

HEADER_SCALE = 1.25
LINK_SCALE = 1.25
PATREON_SCALE = 1.5
PATREON_SPLIT = 2 / 3

# A separator in a layout outside a menu is 0.3 of a row tall at a factor of 1.
SEPARATOR_ROWS = 0.3
BUTTON_SCALE = 1.2
HINT_SPACING = 0.5

# The share of a settings row that its label takes.
LABEL_SPLIT = 0.4


class Setting(Protocol):
    @property
    def attribute(self) -> str: ...

    @property
    def label(self) -> str: ...


class Tab(NamedTuple):
    key: str
    label: str
    icon: Icon
    description: str
    draw: Callable[[UILayout, AddonPreferences], None]


class Link(NamedTuple):
    label: str
    icon: Icon
    url: str


class Action(NamedTuple):
    idname: str
    label: str
    icon: Icon


QUIT = Action("wm.quit_blender", "Quit Blender", "QUIT")
RELOAD = Action("script.reload", "Reload Scripts", "FILE_REFRESH")


# The preferences class declares the selected tab as `tab: ui.tab_property(TABS)`. The
# selected tab is UI state, so it is marked `SKIP_SAVE` and the store does not save it.
def tab_property(tabs: Sequence[Tab]) -> Any:
    items = [(tab.key, tab.label, tab.description, tab.icon, index) for index, tab in enumerate(tabs)]

    return EnumProperty(name="Tab", items=items, default=tabs[0].key, options={"SKIP_SAVE"})


def keymap_tab(host: Host, modes: Sequence[keymaps.Mode], bindings: Sequence[keymaps.Binding]) -> Tab:
    def draw(layout: UILayout, preferences: AddonPreferences) -> None:
        keymaps.draw(layout, modes, bindings)

    return Tab("KEYMAP", "Keymap", "KEY_OPTION", f"The shortcuts {host.name} binds", draw)


def about_tab(host: Host) -> Tab:
    def draw(layout: UILayout, preferences: AddonPreferences) -> None:
        draw_about(layout, host)
        draw_usage_stats(layout, preferences)

    return Tab("ABOUT", "About", "INFO", "Version, links and licensing", draw)


def menu_title(host: Host, prefix: str | None = None) -> str:
    if prefix is None:
        return host.name

    return f"{prefix} · {host.name}"


def sidebar_tab(host: Host) -> str:
    return host.name


# This is the update callback for a setting that only takes effect when the extension registers.
def require_reload(preferences: AddonPreferences, context: Context) -> None:
    bootstrap.request_reload()


def draw_preferences(preferences: AddonPreferences, host: Host, tabs: Sequence[Tab]) -> None:
    layout = preferences.layout
    assert layout is not None

    # If a restart is pending, the settings are hidden, because most
    # of the extension is not registered until Blender restarts.
    if bootstrap.restart_pending():
        _draw_hint(layout, "ERROR", RESTART_MESSAGE, QUIT)

        return

    if host.metadata["rev"] is not None:
        _draw_hint(layout, "EXPERIMENTAL", f"Prerelease {bootstrap.version_string(host.metadata)}, for testing only")

    if bootstrap.reload_pending():
        _draw_hint(layout, "INFO", RELOAD_MESSAGE, QUIT, RELOAD)

    if len(tabs) == 1:
        tabs[0].draw(layout, preferences)

        return

    header = layout.row()
    header.scale_y = HEADER_SCALE
    header.prop(preferences, TAB_PROPERTY, expand=True)

    selected = getattr(preferences, TAB_PROPERTY, None)
    tab = next((tab for tab in tabs if tab.key == selected), tabs[0])
    tab.draw(layout.box().column(), preferences)


def draw_about(layout: UILayout, host: Host) -> None:
    manifest = _manifest()

    heading = layout.column()
    heading.label(text=f"{host.name} v{bootstrap.version_string(host.metadata)}")
    heading.label(text=manifest.get("tagline", ""))

    layout.separator()
    row = layout.row(align=True)
    row.scale_y = LINK_SCALE

    for link in links(host):
        button = row.operator("wm.url_open", text=link.label, icon=link.icon)
        button.url = link.url

    layout.separator()
    support = layout.box().split(factor=PATREON_SPLIT)
    message = support.column(align=True)

    for line in patreon_message(host):
        message.label(text=line)

    # The button is centered beside the message by a separator that fills half the difference in their heights.
    patreon = support.column(align=True)
    patreon.separator(factor=(len(PATREON_MESSAGE) - PATREON_SCALE) / 2 / SEPARATOR_ROWS)
    button_row = patreon.row()
    button_row.scale_y = PATREON_SCALE
    button = button_row.operator("wm.url_open", text="Become a Patron", icon="FUND")
    button.url = PATREON_URL

    layout.separator()
    footer = layout.column()

    for line in credits(manifest):
        footer.label(text=line)


# Draws whether the extension's native group loaded its binary, and if not, the binary it expected,
# so a user can report what is missing. `unavailable` ends the message, such as "predictions are
# disabled". The native group must export `NATIVE_AVAILABLE`, and its binary a `version()` function.
def draw_native_state(layout: UILayout, host: Host, native: ModuleType, unavailable: str) -> None:
    if native.NATIVE_AVAILABLE:
        layout.label(text=NATIVE_LOADED.format(version=native.version()), icon="CHECKMARK")
        layout.separator()

        return

    column = layout.box().column(align=True)
    row = column.row()
    row.alert = True
    row.label(text=NATIVE_MISSING.format(name=host.name, unavailable=unavailable), icon="ERROR")

    # A native group is a package loaded from a file, so it always has a `__file__`.
    assert native.__file__ is not None

    # If Blender extensions do not support this platform, there is no binary path to show.
    try:
        column.label(text=f"Expected: {binary_path(Path(native.__file__).parent)}")
    except ImportError as error:
        column.label(text=str(error))

    layout.separator()


# A setting in `inactive` has no effect because of another setting's value, so its row is grayed out.
def draw_settings(
    layout: UILayout, preferences: AddonPreferences, heading: str, icon: Icon, settings: Iterable[Setting],
    inactive: Container[Setting] = (),
) -> None:
    layout.label(text=heading, icon=icon)
    rows = layout.box().column()

    for setting in settings:
        row = rows.split(factor=LABEL_SPLIT)
        row.enabled = setting not in inactive
        row.label(text=setting.label)
        row.prop(preferences, setting.attribute, text="")

    layout.separator()


def draw_usage_stats(layout: UILayout, preferences: AddonPreferences) -> None:
    if not hasattr(preferences, usage_stats.PREFERENCE):
        return

    layout.separator()
    layout.prop(preferences, usage_stats.PREFERENCE)


def links(host: Host) -> tuple[Link, ...]:
    return (
        Link("Documentation", "HELP", host.docs_url),
        Link("Discord", "COMMUNITY", DISCORD_URL),
        Link("YouTube", "URL", YOUTUBE_URL),
    )


def patreon_message(host: Host) -> list[str]:
    return [line.format(name=host.name) for line in PATREON_MESSAGE]


def credits(manifest: dict[str, Any]) -> list[str]:
    names = [identifier.removeprefix(SPDX_PREFIX) for identifier in manifest.get("license", [])]
    lines = [f"Released under the {LICENSE_NAMES.get(name, name)}" for name in names]

    return lines + [f"Copyright © {holder}" for holder in manifest.get("copyright", [])]


def _manifest() -> dict[str, Any]:
    path = root() / MANIFEST_NAME

    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as error:
        log(f"Couldn't read {path}: {error}")

        return {}


def _draw_hint(layout: UILayout, icon: Icon, message: str, *actions: Action) -> None:
    column = layout.box().column(align=True)

    row = column.row()
    row.alert = True
    row.label(text="", icon=icon)
    row.label(text=message)

    if not actions:
        return

    column.separator(factor=HINT_SPACING)
    buttons = column.row(align=True)
    buttons.scale_y = BUTTON_SCALE

    for action in actions:
        buttons.operator(action.idname, text=action.label, icon=action.icon)
