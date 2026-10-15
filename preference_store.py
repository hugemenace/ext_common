#  ██████╗ ██████╗ ███╗   ███╗███╗   ███╗ ██████╗ ███╗   ██╗
# ██╔════╝██╔═══██╗████╗ ████║████╗ ████║██╔═══██╗████╗  ██║
# ██║     ██║   ██║██╔████╔██║██╔████╔██║██║   ██║██╔██╗ ██║
# ██║     ██║   ██║██║╚██╔╝██║██║╚██╔╝██║██║   ██║██║╚██╗██║
# ╚██████╗╚██████╔╝██║ ╚═╝ ██║██║ ╚═╝ ██║╚██████╔╝██║ ╚████║
#  ╚═════╝ ╚═════╝ ╚═╝     ╚═╝╚═╝     ╚═╝ ╚═════╝ ╚═╝  ╚═══╝
# Extension Common: Shared runtime code for Huge Menace's Blender extensions
# Copyright (C) 2026 Tristan S. & Ian J. (Huge Menace)
# ~~~


import bpy
import json

from pathlib import Path
from typing import Any, NamedTuple, Protocol
from collections.abc import Callable, Iterator, Mapping, Sequence
from bpy.types import AddonPreferences, BoolProperty, Context, EnumProperty, Property

from . import host
from .preferences import get_preferences


SCHEMA = 1
SCHEMA_KEY = "schema"
SECTION = "preferences"
FILE_SUFFIX = "_preferences.json"
TEMPORARY_SUFFIX = ".tmp"
JSON_INDENT = 2

# Changes that land within this many seconds of each other are written to the file together.
SAVE_DELAY = 0.5

BASE_PROPERTIES = frozenset({"rna_type", "bl_idname", "name"})
SAVED_TYPES = frozenset({"BOOLEAN", "INT", "FLOAT", "STRING", "ENUM"})
SAVED_PROPERTIES = (
    bpy.props.BoolProperty, bpy.props.BoolVectorProperty, bpy.props.IntProperty, bpy.props.IntVectorProperty,
    bpy.props.FloatProperty, bpy.props.FloatVectorProperty, bpy.props.StringProperty, bpy.props.EnumProperty,
)


class PreviousName(NamedTuple):
    name: str
    # An enum's items in earlier versions, in their earlier order, each mapped to the item it is now.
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
        # Blender's timers are matched by identity, so the same bound method is registered and unregistered.
        self._timer = self.save

    def path(self) -> Path:
        return Path(bpy.utils.user_resource("CONFIG", create=True)) / f"{host.extension_id()}{FILE_SUFFIX}"

    def register(self) -> None:
        self._annotations = dict(self.kind.__annotations__)
        self.kind.__annotations__ = {name: self._chained(value) for name, value in self._annotations.items()}
        bpy.utils.register_class(self.kind)
        self._load()

    def unregister(self) -> None:
        if bpy.app.timers.is_registered(self._timer):
            bpy.app.timers.unregister(self._timer)

        self.save()
        bpy.utils.unregister_class(self.kind)
        self.kind.__annotations__ = self._annotations

    def save(self) -> None:
        preferences = get_preferences(self.kind)
        data = self._read()
        data[SCHEMA_KEY] = SCHEMA
        data[SECTION] = {prop.identifier: _plain(getattr(preferences, prop.identifier)) for prop in _saved(preferences)}
        self._write(data)

    # Each saved property is rebuilt with an update callback that saves, after running the add-on's own callback.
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

    # The file wins over the values Blender kept. Without a preferences section, the current values are captured.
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

    # Earlier versions kept some values under other names: in raw properties Blender still holds, or in other sections.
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

    # Written beside the file then renamed over it, so a crash part way through leaves the old file whole.
    def _write(self, data: Mapping[str, Any]) -> None:
        path = self.path()
        temporary = path.with_name(path.name + TEMPORARY_SUFFIX)

        try:
            temporary.write_text(json.dumps(data, indent=JSON_INDENT), encoding="utf-8")
            temporary.replace(path)
        except OSError as error:
            host.log(f"Couldn't save {path}: {error}")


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


# A value that no longer fits, such as a removed enum item or the wrong type, is skipped and the property keeps its own.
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


# Blender 5.0 moved the stored values of the add-on's own properties out of its ID properties and into these.
def _raw_properties(preferences: AddonPreferences) -> Any:
    if hasattr(preferences, "bl_system_properties_get"):
        return getattr(preferences, "bl_system_properties_get")()

    return preferences


# Blender keeps an enum as the item's value, which is its index unless the items say otherwise, and a multi-select
# enum as a bitmask of those values. Booleans are kept as 0 or 1.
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
