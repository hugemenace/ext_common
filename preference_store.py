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
import json
import inspect

from pathlib import Path
from typing import Any, NamedTuple, Protocol
from collections.abc import Callable, Iterator, Mapping, Sequence
from bpy.types import Addons, AddonPreferences, BoolProperty, Context, EnumProperty, Property

from . import host
from .preferences import get_preferences


SCHEMA = 1
SCHEMA_KEY = "schema"
SECTION = "preferences"
FILE_SUFFIX = "_preferences.json"
TEMPORARY_SUFFIX = ".tmp"
JSON_INDENT = 2

# Changes made within this many seconds of each other are written to the file together.
SAVE_DELAY = 0.5

BASE_PROPERTIES = frozenset({"rna_type", "bl_idname", "name"})
SAVED_TYPES = frozenset({"BOOLEAN", "INT", "FLOAT", "STRING", "ENUM"})
SAVED_PROPERTIES = (
    bpy.props.BoolProperty, bpy.props.BoolVectorProperty, bpy.props.IntProperty, bpy.props.IntVectorProperty,
    bpy.props.FloatProperty, bpy.props.FloatVectorProperty, bpy.props.StringProperty, bpy.props.EnumProperty,
)


class PreviousName(NamedTuple):
    name: str
    # This maps each of an enum's items in an earlier version to the item it is now, in the earlier order.
    items: Mapping[str, str] | None = None


class DeferredProperty(Protocol):
    function: Callable[..., Any]
    keywords: dict[str, Any]


class PreferenceStore:
    def __init__(
        self,
        kind: type[AddonPreferences],
        previous_names: Mapping[str, PreviousName] | None = None,
        previous_sections: Sequence[str] = (),
    ) -> None:
        self.kind = kind
        self.previous_names = previous_names or {}
        self.previous_sections = tuple(previous_sections)
        self._annotations: dict[str, Any] = {}
        self._loading = False
        self._added_entry = False
        # Blender matches timers by identity, so one bound method is
        # stored and used to both register and unregister the timer.
        self._timer = self.save

    def path(self) -> Path:
        return Path(bpy.utils.user_resource("CONFIG", create=True)) / f"{host.extension_id()}{FILE_SUFFIX}"

    # Properties that the class inherits from a mixin are copied onto the class with
    # the chained callback, which Blender uses in place of the mixin's own declaration.
    def register(self) -> None:
        self._added_entry = _ensure_entry()
        self._annotations = dict(self.kind.__annotations__)
        annotations = {**_mixin_annotations(self.kind), **self._annotations}
        self.kind.__annotations__ = {name: self._chained(value) for name, value in annotations.items()}
        bpy.utils.register_class(self.kind)
        self._load()

    def unregister(self) -> None:
        if bpy.app.timers.is_registered(self._timer):
            bpy.app.timers.unregister(self._timer)

        self.save()
        bpy.utils.unregister_class(self.kind)
        self.kind.__annotations__ = self._annotations

        if self._added_entry:
            _remove_entry()
            self._added_entry = False

    def save(self) -> None:
        preferences = get_preferences(self.kind)
        data = self._read()
        data[SCHEMA_KEY] = SCHEMA
        data[SECTION] = {prop.identifier: _plain(getattr(preferences, prop.identifier)) for prop in _saved(preferences)}
        self._write(data)

    # Each saved property is rebuilt with an update callback that
    # runs the extension's own callback, then schedules a save.
    def _chained(self, annotation: DeferredProperty) -> DeferredProperty:
        if getattr(annotation, "function", None) not in SAVED_PROPERTIES:
            return annotation

        keywords = annotation.keywords

        if "SKIP_SAVE" in keywords.get("options", ()):
            return annotation

        update: Callable[[AddonPreferences, Context], None] | None = keywords.get("update")

        def chained(preferences: AddonPreferences, context: Context) -> None:
            if self._loading:
                return

            if update is not None:
                update(preferences, context)

            self._save_later()

        return annotation.function(**{**keywords, "update": chained})

    def _save_later(self) -> None:
        if not bpy.app.timers.is_registered(self._timer):
            bpy.app.timers.register(self._timer, first_interval=SAVE_DELAY, persistent=True)

    # The values in the file replace the values that Blender kept. If the file has no preferences
    # section, any values stored by earlier versions are captured, and then everything is saved.
    def _load(self) -> None:
        preferences = get_preferences(self.kind)
        data = self._read()
        values = data.get(SECTION)
        saved = isinstance(values, dict)
        self._loading = True

        try:
            if saved:
                self._apply(preferences, values)
            else:
                self._capture(preferences, data)
        finally:
            self._loading = False

        if not saved:
            self.save()

    def _apply(self, preferences: AddonPreferences, values: Mapping[str, Any]) -> None:
        for prop in _saved(preferences):
            if prop.identifier in values:
                _set(preferences, prop, values[prop.identifier])

    # Earlier versions stored some values under other names, either in the raw
    # properties that Blender still holds or in other sections of the file.
    def _capture(self, preferences: AddonPreferences, data: Mapping[str, Any]) -> None:
        sections = [data[name] for name in self.previous_sections if isinstance(data.get(name), dict)]
        raw = _raw_properties(preferences)

        for prop in _saved(preferences):
            previous = self.previous_names.get(prop.identifier)
            name = previous.name if previous is not None else prop.identifier

            if previous is not None and raw is not None and name in raw.keys():
                _set(preferences, prop, _from_raw(prop, raw[name], previous))

            for section in sections:
                if name in section:
                    _set(preferences, prop, _renamed_items(section[name], previous))

    def _read(self) -> dict[str, Any]:
        path = self.path()

        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as error:
            host.log(f"Couldn't read {path}: {error}")

            return {}

        return data if isinstance(data, dict) else {}

    # The data is written to a temporary file that then replaces the
    # real one, so a crash part way through leaves the old file intact.
    def _write(self, data: Mapping[str, Any]) -> None:
        path = self.path()
        temporary = path.with_name(path.name + TEMPORARY_SUFFIX)

        try:
            temporary.write_text(json.dumps(data, indent=JSON_INDENT), encoding="utf-8")
            temporary.replace(path)
        except OSError as error:
            host.log(f"Couldn't save {path}: {error}")


# Blender adds an extension's entry to the preferences only when the extension is enabled
# there. An extension enabled for one session, with `--addons` or `addon_utils.enable`, has no
# entry, so the store adds one, as Blender does when it enables an extension there. Otherwise,
# the extension has no preferences, and registration fails when the store loads them.
def _ensure_entry() -> bool:
    addons = _addons()

    if host.package() in addons:
        return False

    addons.new().module = host.package()

    return True


# The store removes only an entry it added, so an extension enabled for one session stays out of the saved preferences.
def _remove_entry() -> None:
    addons = _addons()
    entry = addons.get(host.package())

    if entry is not None:
        addons.remove(entry)


def _addons() -> Addons:
    preferences = bpy.context.preferences
    assert preferences is not None

    return preferences.addons


def _mixin_annotations(kind: type) -> dict[str, Any]:
    annotations: dict[str, Any] = {}

    for base in reversed(kind.__mro__[1:]):
        if base is not object and not issubclass(base, bpy.types.bpy_struct):
            annotations.update(inspect.get_annotations(base))

    return annotations


def _saved(preferences: AddonPreferences) -> Iterator[Property]:
    for prop in preferences.bl_rna.properties:
        if prop.identifier in BASE_PROPERTIES or prop.is_skip_save or prop.is_readonly:
            continue

        if prop.type in SAVED_TYPES:
            yield prop


def _plain(value: Any) -> Any:
    if isinstance(value, (bool, int, float, str)):
        return value

    if isinstance(value, set):
        return sorted(value)

    return [_plain(element) for element in value]


# If a value no longer fits the property, such as a removed enum item or a value of
# the wrong type, the value is skipped and the property keeps its current value.
def _set(preferences: AddonPreferences, prop: Property, value: Any) -> None:
    if isinstance(prop, EnumProperty) and prop.is_enum_flag and isinstance(value, list):
        value = set(value)

    try:
        setattr(preferences, prop.identifier, value)
    except (TypeError, ValueError):
        pass


def _renamed_items(value: Any, previous: PreviousName | None) -> Any:
    if previous is None or previous.items is None:
        return value

    if isinstance(value, list):
        return [previous.items.get(item, item) for item in value]

    return previous.items.get(value, value)


# Blender 5.0 moved the stored values of the extension's properties
# from its ID properties into `bl_system_properties_get()`.
def _raw_properties(preferences: AddonPreferences) -> Any:
    if hasattr(preferences, "bl_system_properties_get"):
        return getattr(preferences, "bl_system_properties_get")()

    return preferences


# Blender stores an enum as its item's value, which is the item's index unless the items set their
# own values. A multi-select enum is stored as a bitmask of those values, and a boolean as 0 or 1.
def _from_raw(prop: Property, raw: Any, previous: PreviousName) -> Any:
    if isinstance(prop, EnumProperty):
        items = list(previous.items.values()) if previous.items is not None else None

        if prop.is_enum_flag and items is not None:
            return [item for index, item in enumerate(items) if raw & 1 << index]

        if prop.is_enum_flag:
            return [item.identifier for item in prop.enum_items if raw & item.value]

        if items is not None:
            return items[raw] if 0 <= raw < len(items) else None

        return next((item.identifier for item in prop.enum_items if item.value == raw), None)

    if isinstance(prop, BoolProperty) and prop.is_array:
        return [bool(element) for element in raw]

    if isinstance(prop, BoolProperty):
        return bool(raw)

    if hasattr(raw, "to_list"):
        return raw.to_list()

    return raw
