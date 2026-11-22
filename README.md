# Extension Common

Shared runtime code for Huge Menace's Blender extensions

Every Huge Menace extension carries a copy of this repository as its `common/` package. It holds what the extensions share inside Blender:
- how they register;
- their preferences and keymaps;
- poll checks and error reporting;
- loading a native module;
- the geometry, mesh and modifier helpers behind their modelling tools.

The extensions behave the same way, and a fix here reaches all of them. It's for developers. Users get it inside each extension and never install it themselves.

## Features

- **Registration:** `bootstrap` and `registration` find the extension's module groups, register them in a fixed order, reload them so Reload Scripts picks up every change, and unwind cleanly when a group fails.
- **Restart after an update:** an extension with a native module is held back after an update until Blender restarts, since a loaded native module can't be replaced. The user gets a prompt to restart.
- **Native modules:** `native` loads the `_native-<platform>` binary built for the running platform.
- **Preferences that survive a reinstall:** `preference_store` saves every preference to `<id>_preferences.json` in Blender's config folder and restores it after a reinstall or update, including values saved under earlier names.
- **Preference tabs and menu titles:** `ui` draws the tabs, the About tab, and notices for a pending restart, a pending reload and a prerelease build. `ui.menu_title` gives a menu the extension's name, after a prefix if there is one, such as `Bevel · Example`, and `ui.sidebar_tab` names the extension's tab in the sidebar.
- **Keymaps:** `keymaps` registers a table of key bindings and removes exactly those items again. It also draws them in the preferences as an enable toggle and key per binding. `menus.CallMenuBase` is the operator a binding opens a menu or pie menu with, and `shortcuts` writes tooltips that list what Ctrl, Alt and Shift change, and picks a shortcut letter for each label.
- **Poll checks:** `polling` has checks for each Blender mode and selection state, with `poll_with_message` to tell the user why an operator is unavailable. `native_checks` tells the user to restart Blender if the extension's native module did not load.
- **Error reporting:** `errors` prints the traceback and shows a popup with a link to the extension's support page. The `reports_errors` decorator does this for an operator's `execute`, `invoke` or `modal`, and cancels the operator.
- **Geometry:** `planes`, `circles`, `polygons`, `arrangements` and `view_space` hold the maths behind interactive modelling tools. That covers planes from a face, edge, vertex or the view, the visual centre of a polygon, and splitting crossing edges into faces.
- **Meshes and objects:** `meshes`, `attributes`, `vertex_groups` and `materials` read and write edit-mode selections, attributes, weights and materials. `edges` reads edge marks and face angles, and groups edges into chains and closed loops. `uv_selection` and `bones` read and write UV and pose bone selections the same way on every supported Blender version. `objects`, `modifiers`, `booleans`, `lattices` and `node_groups` create and arrange objects, and build modifier stacks that behave the same on every supported Blender version.
- **Mesh data for native code:** `mesh_arrays` reads triangles, world-space positions, normals and tangents, UVs, UV pins and selection, and attributes as flat numpy arrays, ready to pass to a native module. `images` reads and writes image pixels the same way, and keeps generated images inside the .blend file.
- **Profiling:** `profiling` times named phases of a long operation and reports the process's peak memory.
- **Interaction:** `picking` finds the face, edge or vertex under the cursor, and `elements` gives its centre and plane. `units` shows and reads values in the scene's units, `drawing` draws viewport overlays, and `viewports` hides and restores the 3D view's overlays and shading.
- **Helpers:** `preferences.get_preferences` returns the extension's typed preferences, `operators.OperatorResult` types operator return values, and `host` holds the extension's details.

## Requirements

- Blender 4.5 LTS or newer.

## Using It

[Huge Menace's extensions](https://extensions.hugemenace.co) use it, apart from the themes, which hold no code.

Each one mounts it as a submodule rather than installing it as a wheel. Blender installs every extension's wheels into one shared folder, where two extensions on different versions would collide. Each copy imports under its own extension, such as `bl_ext.<repository>.relay.common`, so extensions never share its state. For the same reason it only uses relative imports, and it takes every name it shows from the `Host` record the extension passes in.

### Adding It to an Extension

1. Mount it as `common/`:

   ```
   git submodule add https://github.com/hugemenace/ext_common.git common
   ```

2. Make sure the `include` list in `ext.toml` covers `common/*.py`, so it goes into the extension zip.

3. Describe the extension and hand its `modules` package to `bootstrap` in the root `__init__.py`:

   ```python
   from . import modules
   from .common import bootstrap
   from .common.host import Host, Metadata


   METADATA: Metadata = {
       "version": (1, 0, 0),
       "hash": None,
       "rev": None,
   }

   HOST = Host(
       name="Example",
       metadata=METADATA,
       support_url="https://example.com/support",
       docs_url="https://example.com/docs",
   )


   def register() -> None:
       bootstrap.register(HOST, modules)


   def unregister() -> None:
       bootstrap.unregister()
   ```

   `hash` and `rev` stay `None` in the source. Packaging writes the commit hash into the zip, and the prerelease number for a prerelease.

### Module Groups

Each subpackage of `modules/` is a group. Groups register in order of their `ORDER` value, then by name, and unregister in reverse:

| ORDER | Group |
|---|---|
| -90 | `native` |
| -75 | `config` |
| -70 | `preferences` |
| -50 | `lib` |
| 0 | feature groups, the default |
| 100 | `postload`, for keymaps |

A group's `__init__.py` holds only its `ORDER`, or nothing for a feature group, which takes the default:

```python
ORDER = -50
```

Every module in a group is found automatically, and needs a `register()` and `unregister()` only if it registers something. A module registers after the modules in its group that it imports from, so nothing needs listing by hand. A group's modules are loaded only after the groups before it have registered, so a value one of them sets, such as `NATIVE_AVAILABLE`, is current wherever it's imported. A group that defines its own `register`, such as `native`, registers itself instead, and its modules are not collected.

An empty file named `DEBUG` at the extension's root makes `registration.is_debug()` true.

### Native Modules

An extension with a native module has a `native` group. Its `__init__.py` passes its `globals()` to `native.load_into`, which loads `_native-<platform>` from that folder, adds the binary's exports to the group, and returns whether it loaded.

After an update, a native module from the version that was running stays loaded until Blender quits. So in that same session, `bootstrap` registers only the groups up to and including `preferences`, except `native`, plus `postload`. It shows a prompt to restart and `restart_pending()` returns true until then.

### Preferences

```python
import bpy

from bpy.props import BoolProperty

from ... import HOST
from ...common import ui
from ..lib import keymap
from ...common.host import package
from ...common.preference_store import PreferenceStore


TABS = (
    ui.Tab("GENERAL", "General", "PREFERENCES", "How Example behaves", draw_general),
    ui.keymap_tab(HOST, keymap.MODES, keymap.BINDINGS),
    ui.about_tab(HOST),
)


class ExamplePreferences(bpy.types.AddonPreferences):
    bl_idname = package()

    tab: ui.tab_property(TABS)
    sidebar: BoolProperty(name="Sidebar (requires reload)", default=True, update=ui.require_reload)

    def draw(self, context: bpy.types.Context) -> None:
        ui.draw_preferences(self, HOST, TABS)


STORE = PreferenceStore(ExamplePreferences)


def register() -> None:
    STORE.register()


def unregister() -> None:
    STORE.unregister()
```

- **The store** registers the class, restores the saved values, and saves each change. Properties marked `SKIP_SAVE`, such as the selected tab, aren't saved. When a preference is renamed, map its new name to `PreviousName("<earlier name>")` in the store's `previous_names`, and its saved value carries over.
- **`ui.require_reload`** marks a setting that only takes effect when the extension registers again. Changing it shows a notice offering Reload Scripts.
- **The About tab** shows the name and version, links to the `Host` documentation, Discord and YouTube, a box asking for support on Patreon, and the tagline, license and copyright from `blender_manifest.toml`.
- **`get_preferences(ExamplePreferences)`** returns the preferences anywhere else in the extension, typed as that class.

### Keymaps

A table in the extension lists its bindings:

```python
from ...common.keymaps import Mode, Binding


MODES = (
    Mode("Object Mode", "Object Mode", "OBJECT_DATAMODE"),
)

BINDINGS = (
    Binding("Example Menu", "wm.call_menu", "Object Mode", "F", properties={"name": "EXAMPLE_MT_main"}),
)
```

A module in the `postload` group registers it:

```python
from ...common import keymaps
from ..lib.keymap import BINDINGS


def register() -> None:
    keymaps.register(BINDINGS)


def unregister() -> None:
    keymaps.unregister()
```

- **Removal:** unregistering removes exactly the items it added. A binding the user or another extension made on the same key stays.
- **The user's changes** are kept, since Blender stores them separately and applies them again when the extension registers.
- **Blender 4.5:** the exception is that switching the extension off and on again, an update included, drops the user's changes to bindings of the extension's own operators. A restart keeps them, and Blender 5.0 and newer keep them in every case.
- **Identifying a binding:** its row in the preferences finds it by operator and operator properties, since the user can change its key. Bindings in one keymap that share both are told apart by the order they're listed in.
- **Bindings a preference switches:** give the binding an `active` check, such as `active=lambda: not example_preferences().pie_menu`, and call `keymaps.refresh()` from the preference's update callback. A binding whose check fails is switched off, and its row is hidden.

### Updating

An extension picks up a new release by moving its `common` submodule to the release's tag. Releases within one major version keep every public name working.

## Reporting Issues

Report bugs and request features on the [issue tracker](https://github.com/hugemenace/ext_common/issues). For a bug, include your Blender version, operating system, the extension and its version, and the steps that cause it.

## Development

```
git clone --recursive https://github.com/hugemenace/ext_common.git
cd ext_common
python tooling/bootstrap.py
python tooling/bootstrap.py --hook
python tooling/check.py
```

- `--recursive` checks out the `tooling/` submodule, the shared tooling. In a clone made without it, run `git submodule update --init`.
- `bootstrap.py` needs Python 3.14, the version CI uses. It creates `.venv` with the development dependencies. Then `--hook` installs git hooks that check the formatting of the staged files and the commit message before each commit.
- `check.py` runs every check a release needs.
- **Tests outside Blender:** pytest covers the modules that don't import `bpy`.
- **Tests in Blender:** the rest are tested in Blender through a probe extension in `tests/addon/`, which carries this repository as its `common/` package. Those tests need `BLENDER_MIN` and `BLENDER_LATEST` set to Blender 4.5.0 and the latest release, and are skipped without them.

## Contributing

Contributions are welcome. Before changing code, read [AGENTS.md](AGENTS.md) for how this repository fits together, and [tooling/agents/conventions.md](https://github.com/hugemenace/ext_tooling/blob/main/agents/conventions.md) for the style, naming and commit conventions every Huge Menace repository follows. Both apply to people and coding agents alike.

- Open an issue to discuss anything large before starting on it.
- Keep each pull request to one change. Its title is a conventional commit, such as `fix: keep the selection after undo`.

## Supporting Huge Menace

Extension Common is free and open source. If it saves you time, you can support its development on [Patreon](https://www.patreon.com/hugemenace).

## License

Extension Common is free software, licensed under the GNU General Public License, version 3 or later. See [LICENSE](LICENSE) and [gpl-3.0.txt](gpl-3.0.txt).
