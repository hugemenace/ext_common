# Extension Common

The shared runtime code for Huge Menace's Blender extensions. It covers:
- registration;
- the restart after an update;
- native modules;
- preferences and their store;
- keymaps;
- the preferences UI;
- poll checks and error reporting;
- the geometry, mesh, object and modifier helpers behind modelling tools, picking and viewport drawing.

Every extension mounts this repository as its `common/` submodule, so a change here reaches all of them once they move to the new tag.

The shared conventions in `tooling/agents/conventions.md` apply here too. Read them before changing anything:

@tooling/agents/conventions.md


## Layout

```
ext_common/
├── host.py               Host, Metadata and Icon; the extension's package, ID and root; log()
├── registration.py       finds groups and their modules, registers them in ORDER, reloads, unwinds on failure
├── bootstrap.py          the extension's entry point, the version string, the restart and reload flags
├── native.py             loads _native-<platform> into the extension's native group
├── errors.py             the error popup with a link to the extension's support page, and reports_errors, which
│                         reports an operator method's error and cancels it
├── operators.py          OperatorResult; ModalProgress, a modal operator's timer and its progress in the status bar,
│                         with the time elapsed and an estimate of the time left; JobWatch, which notes Esc while a
│                         Blender job runs; run_operator, which runs an operator by idname with a typed result
├── preferences.py        get_preferences(kind); the Toggle, Limit, Amount and Choice records a setting is described by,
│                         and the properties built from them
├── preference_store.py   saves preferences to <id>_preferences.json and restores them
├── polling.py            the ctx_* checks, poll_with_message, the named bundles of checks, native_checks, the
│                         context's objects, and the mode and select modes
├── menus.py              CallMenuBase, the operator that opens an extension's menu or pie menu and counts the menu,
│                         or cancels with a message for a name that is not a menu
├── shortcuts.py          tooltips that list what Ctrl, Alt and Shift change, and shortcut letters for labels
├── keymaps.py            the binding table, its registration, the preference rows, and bindings a preference switches
├── ui.py                 the preference tabs, sections of settings, the About tab and its usage stats setting, the notices,
│                         the native module's state, menu titles and the sidebar tab
├── usage_stats.py        the usage stats: the preferences mixin, counting operators and menus, the sends
├── usage_state.py        the usage stats file shared by Blender sessions, the beacons, and sending them
├── planes.py             Plane from a matrix, the view, an element or three points; projection and rays
├── circles.py            the circumcentre of three points, and points on a circle
├── polygons.py           the point deepest inside a polygon, a port of polylabel
├── view_space.py         where points lead and which way they wind, as seen from the view
├── arrangements.py       splits crossing edges where they meet and fills the faces they enclose
├── units.py              formats lengths and angles in the scene's units, parses them in those or in units typed
│                         with the value, and says how long ago a time was
├── drawing.py            GPU drawing for viewport overlays: points, lines, discs, fills, rounded rectangles
├── meshes.py             mesh access, the edit-mode BMesh and its active elements, the elements of a select mode,
│                         linked groups of elements, temporary evaluated meshes, UV maps, edit-mode selections,
│                         clearing edge marks
├── caches.py             ObjectCache, a value built from an object's geometry, dropped when the geometry changes
├── app_handlers.py       adds a handler to one of Blender's handler lists once, and removes it if it is there
├── predict_tokens.py     token names and their families, and the GLOBAL tokens for the mode and how predictions ran
├── predict_tables.py     operator table entries, version patches, and matching and sorting entries against tokens
├── predict_files.py      custom prediction files: writing and verifying them, and merging them into a table
├── predict_cache.py      each mode's tokens from each predictor, marked stale by depsgraph updates
├── predict_engine.py     PredictorBase, PredictionSettings, and running a mode's predictors within its limits
├── predict_preferences.py the settings every extension with predictions offers: predictions on or off, and automatic skipping
│                         with its time limit
├── predict_edit_mesh.py  reading the edit mesh into an extension's EditMeshAnalyser
├── predict_menus.py      SimpleMenuBase, PredictMenuBase, and predictions drawn inside another layout
├── predict_analysers.py  the analysers' stubs, which each extension's native group imports
├── crate/                the Rust library crate the extensions' native modules share: the prediction analysers and their
│                         tokens, and Blender's quad loop step
├── test_module/          a native module holding only the analysers, built for this repository's tests
├── edges.py              edge marks and face angles, an edge's other vertex, groups of selected edges, closed loops
├── uv_selection.py       the active UV layer, and the UV selection read and written in edit mode, with or without sync,
│                         across Blender versions
├── bones.py              an object's armature and pose, and the pose bone selection across Blender versions
├── curves.py             an object's curve, its control points and their selection
├── mesh_arrays.py        triangles, the topology, world-space vectors, UVs and attributes as flat numpy arrays
├── objects.py            creates, parents, aligns, measures, selects, duplicates and removes objects
├── attributes.py         mesh domains, and named attributes read and written in edit mode
├── vertex_groups.py      the active deform layer, and vertex group weights read and written in edit mode
├── materials.py          viewport and shader colours, object and face materials
├── modifiers.py          adds modifiers with working settings, orders the stack, and finds modifiers by kind, such as
│                         Blender's Smooth by Angle
├── booleans.py           the boolean solver across Blender versions, and the booleans that use an object
├── lattices.py           an object's lattice, lattices that wrap an object, their resolution and snapshots
├── node_groups.py        Geometry Nodes modifier inputs across Blender versions
├── picking.py            the BVH tree of a BMesh, and the face, edge or vertex under the cursor
├── elements.py           the centre, plane and radius of a picked face, edge or vertex
├── images.py             image pixels as numpy arrays, data images, and keeping generated images in the file
├── files.py              whether a path is relative to an unsaved file; output folders that can be written to
├── profiling.py          phase timings and peak memory for long operations
├── viewports.py          the 3D view's region, overlays and shading, and a stash that outlives the session
├── __init__.py           banner only; each module is imported on its own
├── ext.toml              name, tagline and year (there is no manifest), blender_tests
└── tests/
    ├── test_*.py         pytest, one file per module that doesn't import bpy
    ├── test_blender.py   runs the probe extension in Blender for everything else
    └── addon/            the probe extension, which carries this repository as its common/
```


## Rules for This Repository

- **Vendored, never installed.** Each extension has its own copy, imported under its own package (`bl_ext.<repository>.<id>.common`). So:
  - imports are relative only, and nothing assumes the package's own name;
  - module-level state belongs to one extension, which is why `bootstrap` and `keymaps` can keep it;
  - no Blender class is registered with a fixed idname.
- **The `Host` record** carries everything an extension is named or linked by: its display name, `METADATA`, support URL and documentation URL. Functions that need it take it as an argument. Constants that are shared across every extension, such as the usage stats service's address and the Discord, YouTube and Patreon links, are kept in `common` itself, so each has one source and cannot drift between extensions. The package, extension ID and root are derived from this module's own path in `host.py`, so they're never passed in.
- **Generic code belongs here.** It's the standard library of the extensions: anything that isn't tied to one extension's own features, such as poll checks, maths and geometry helpers. That holds even while only one extension uses it, since others, and extensions still to come, will. Only code that plainly belongs to one extension stays in it, such as Relay's utilities.
- **Public names are permanent within a major version.** Every extension calls them, so renaming or removing one, or changing its parameters, is a breaking change: a `!` commit and a new major version.
- **Blender assumptions are measured.** Before relying on how Blender behaves, check it headlessly on 4.5.0 and on the latest release, not 4.5 alone. Behaviour has differed between them, as the keymap notes below show.


## Testing

- **pytest without Blender** covers the modules with no runtime `bpy` import: `host`, `registration`, `native`, `operators`, `polling`, `caches`, `app_handlers`, `profiling`, `usage_state`, and every `predict_` module but `predict_menus` and `predict_edit_mesh`. `fake-bpy-module` installs stubs only, so `bpy` can't be imported under pytest. Keep `bpy` out of these modules, or behind `if TYPE_CHECKING:`, and test them with fakes and monkeypatching (`host.package`, a fake context).
  - A class that Blender registers, or a mixin for one, can't name those types in its class annotations, even with `from __future__ import annotations`. Blender resolves the annotations while registering, and prints a traceback for a name it can't find. Declare such an attribute's type in an `if TYPE_CHECKING:` block in the class, as `ModalProgress` does.
- **The Blender tests** in `test_blender.py` cover the rest.
  - `run_probe` zips `tests/addon/` with this repository's modules as its `common/`, installs it into a throwaway profile, enables it, and runs a script in the background.
  - The tests print labelled lines and assert on them.
  - They run on `BLENDER_MIN` and `BLENDER_LATEST`, and are skipped when neither is set.
  - The geometry, mesh and object helpers run against the factory scene and its default cube. Background Blender
    has no viewport, so picking runs against a stand-in orthographic view built from plain objects.
- **The probe extension** is a small extension built the way a real one is. To test something new, give the probe what it needs:
  - a group;
  - a preference;
  - a binding;
  - a tab;
  - an operator.
- **Rust** runs through `check.py`'s `rust` check, which covers `crate` and `test_module`.
- **The analysers** are tested in `tests/test_analyse_<mode>.py`, `tests/test_analyse_shape.py`, `tests/test_analyse_intersection.py` and `tests/test_helper_functions.py`, through `test_module`, a native module whose `#[pymodule]` only calls `common::register`. Build it first with `build_native.py`. `tests/test_predict_analysers.py` checks that the stubs in `predict_analysers.py` declare exactly what `register` adds, with each parameter in order, and give each array the dtype in its Rust signature. `tests/test_analyse_arrays.py` checks that an array that is not contiguous raises an error instead of closing Blender.
- **Drawing can't be tested headlessly.** Blender has no layout or GPU drawing in the background. After changing a popup, a notice, a preference tab or `drawing`, check it by hand in a running Blender, with the probe or an extension that uses it installed.
- `tests/` is a package, so tests import the modules relatively (`from .. import registration`).


## How the Modules Fit Together

- **Registration.** The extension's root calls `bootstrap.register(HOST, modules)`. `bootstrap` asks `registration` for the groups in `ORDER`, then registers them. For each group, `registration` loads the modules in its folder, in the order of their sibling imports, then registers them. A module that was already loaded when registration began, after Reload Scripts or when the extension is enabled again, is reloaded from disk. Any other module is imported, so each module runs once on the first registration in a session. A group's modules are loaded only after the groups before it have registered, so a module that imports a value such as `NATIVE_AVAILABLE` by name sees the value those groups set. A group that defines its own `register`, such as `native`, registers itself instead. A module that fails to register unwinds the modules registered before it in its group, then everything registered before that group, and unregistering never stops part way.
- **Reload Scripts.** Blender disables every extension, reloads only each extension's root module, then enables it again. The root calls `registration.reload_package` on its `common` before it reads anything from it, which reloads each loaded module after the siblings it imports from. The root also makes this call when it is first imported, when `common`'s modules have only just been imported, so the first call only marks the package, and the calls after it reload. The root imports `common`'s modules whole (`host.Host`, not `from .common.host import Host`), because a reload replaces the names inside a module but not the module object. If `script.reload` is called from Python, Blender runs the reload from a timer, so the Blender test calls `bpy.utils.load_scripts(reload_scripts=True)` directly.
- **The restart after an update.** Only an extension with a `native` group is held back, since a loaded native module can't be replaced until Blender quits.
  - **The record:** `<id>_version.json` in Blender's config folder holds the version, hash and process ID of the last full registration.
  - **When it holds back:** only when that record is from the same process and a different version or hash.
  - **What registers then:** the groups up to and including `preferences`, except `native`, plus `postload`.
  - **What the user sees:** a popup, and `restart_pending()` makes `ui` show only the restart notice.
  - So a fresh install, a background run and CI never wait for a restart.
- **Another copy.** Blender loads an extension from each repository as its own module, so the same extension installed from two repositories is enabled twice, and both copies register the same class names. `bootstrap.register` registers nothing if another `bl_ext.<repository>.<id>` module has already registered, which Blender marks with `__addon_enabled__`. It logs which repository the other copy is in and opens a popup asking the user to remove one copy. A copy built before this check, such as an earlier closed release, still clashes if it loads second.
- **Usage stats.** An extension sends anonymous usage stats if its preferences class inherits `usage_stats.UsageStatsPreferences`, which adds the `send_usage_stats` setting. Every extension sends to the same service, so its addresses, `PRODUCTION_ENDPOINT` and `STAGING_ENDPOINT`, are constants in `usage_stats`. The About tab draws the setting.
  - **When:** `bootstrap.register` calls `usage_stats.start` after a full registration, and `unregister` calls `stop`. Nothing is counted or sent in background Blender, from a working copy (`METADATA` has no hash), or while the setting is off. A formal release (`METADATA`'s `formal_release`, which only CI sets for a stable release) sends to production. Every other packaged build, such as a prerelease or a zip built locally, sends to staging. Nothing is sent while `bpy.app.online_access` is off. The setting and online access are checked before every send.
  - **Operators:** `start` wraps the `execute`, `invoke` and `modal` of every operator the extension registers, and counts a run that finishes, once per run. An operator opts out with `count_usage = False`. The extension's own operator that opens its menus, a subclass of `menus.CallMenuBase`, opts out and calls `usage_stats.count_menu(name)`, so the menu is counted instead. The operator takes any menu's name, so only a menu the extension registers is counted. Blender passes an operator method its arguments by the number of parameters the function declares, so each wrapper declares the same ones.
  - **The file:** `usage_stats.json` in the extension's `extension_path_user` folder holds the versions already reported, in the order they were first reported, and the counts, or `usage_stats_staging.json` for a build that sends to staging. A prerelease has the same version as its stable release, so the separate file keeps a version reported to staging from stopping production's update beacon. Blender removes the folder when the extension is uninstalled, so a reinstall is a fresh install, and keeps it through an update. Every change is a locked read and write of the file, so two Blender sessions merge their counts. Two sessions can run different versions, if one was opened before an update, so each version is reported once. The file also keeps `reported_version`, the last version reported, which is all that earlier releases read.
  - **Sends:** at startup and then hourly, on another thread. An install beacon is sent until one is accepted for the running version. Counts are taken out of the file for a send. They are put back if the send fails, and dropped if the service rejects them with 400, 413 or 415. Any other status is a failed send, because Cloudflare, in front of the service, can answer another 4xx, such as 403 or 429, to a beacon the service would accept. A redirect is not followed, and counts as a failed send, because a sign-in page in front of the service would answer 200. Nothing is sent when Blender quits, so the next session sends the counts a session left. At startup, saved counts older than 24 hours, or from an earlier version, are dropped.
  - **The store:** `PreferenceStore` copies properties a class inherits from a mixin onto the class with its chained callback, so a change to the setting is saved straight away. Blender uses the class's own declaration in place of the mixin's.
- **Predictions.** A predict menu predicts which of its operators fit the context, from tokens such as `OBJECTS::TARGET_HAS_PARENT`.
  - **Tokens and analysers:** each token family is a class in `predict_tokens`, and every token but `GLOBAL`'s is also a constant in `crate/src/predict/tokens.rs`, produced by an analyser in `crate`. Most analysers read one mode's data. `MeshShapeAnalyser` reads each selected mesh in object mode and gives the `SHAPE` tokens that every one of them has, and `SHAPE::HAS_OVERLAPPING_VERTICES` if any of them has vertices closer than 0.1 mm. `MeshIntersectionAnalyser` triangulates each selected mesh's faces itself and gives `INTERSECTION::WITH_ACTIVE` if every other selected mesh meets the active one. `register` adds the analysers to an extension's native module, so its predictors call them through that module. A new token goes in both files, and `tests/test_predict_tokens.py` checks that they agree.
  - **Predictors:** a mode's predictors read its data and store tokens. A predictor that sets `families` only runs for a menu whose entries match a token of one of those families. `predict_edit_mesh.analyse_edit_mesh` reads the edit mesh into the `EditMeshAnalyser` from the extension's native module, so every extension's edit mesh predictor reads it the same way. In each select mode, it also says whether the selection has a length or area to set: `VERTICES::SELECTION_IS_NON_COINCIDENT_PAIR` for exactly two vertices in different positions, and `EDGES::SELECTION_IS_SEPARATE` and `FACES::SELECTION_IS_SEPARATE_QUADS` for edges or quads that each have a length or an area and share no vertex, as a tool that moves each element on its own needs. `predict_engine` adds the `GLOBAL` tokens for the mode, the select mode and how the predictions ran.
  - **Groups:** a menu's `groups` are operator tables, each a dict of modes, operator sets and variants. An entry is predicted if any item of its `match_tokens` matches: a token, or a group of tokens that must all be present. Predictions are sorted by `score`.
  - **The cache:** each predictor's tokens are kept for each mode until a depsgraph update to the mode's data marks them stale. A UV selection without sync does not reach the depsgraph, so UV tokens are also stale once the last registered operator changes. The extension calls `predict_cache.register` and `unregister` to add and remove the handler.
  - **Heavy scenes:** above a mode's element limit, the predictions are skipped. With automatic limits on, a mode only gets a limit once a run takes longer than `max_time`. `predict_engine.reset` clears the limits and the cache.
  - **Settings:** the extension builds a `PredictionSettings` from its preferences in its menu's `_settings`, so `common` reads no preferences of its own.
  - **Submenus:** each mode's submenus are linked below the predictions, or drawn inline if `collapse_submenus` is off or the predictions were skipped. A submenu drawn inline uses its `draw` function if it has one, so an extension can draw its own items, or else its `items`. The menu only draws a separator below something, so it never starts with one.
  - **Custom files:** `predict_files` writes a table as JSON, and merges the files listed in the preferences file into a copy of it. The extension passes in the paths, and `Renames` for idnames and tokens an earlier version wrote.
- **The reload flag.** `ui.require_reload` is the update callback for a setting that only takes effect on register. It sets `bootstrap`'s reload flag, and the next `bootstrap.register` clears it, which covers Reload Scripts. Neither flag is a preference property.
- **Preferences.** The `preferences` group registers the class through `PreferenceStore`. The store wraps every property's update callback, restores saved values without firing them, and saves after each change. It skips `SKIP_SAVE` properties. If the extension is enabled for one session, with `--addons` or `addon_utils.enable`, Blender gives it no entry in the preferences, so the store adds one, and removes it again when the extension is disabled.
- **Keymaps.**
  - **Registering:** `keymaps.register(BINDINGS)` adds each binding to the add-on keyconfig and keeps the exact items, and `unregister` removes only those.
  - **Space and region:** each keymap takes its space and region from Blender's own keymap of that name. Blender silently ignores a binding in a keymap whose space differs.
  - **Preference rows:** they draw the user keyconfig's copy of each binding, found by operator and properties. Blender saves only changes made to that copy, and changes to the add-on keyconfig's items are lost on a restart.
  - **Bindings that share an operator and properties:** Blender puts the extension's items at the start of the user keymap, in the reverse of the order they were registered in, so `user_keymap_item` tells them apart by that order. Measured on 4.5 and 5.2 in a windowed session. Background Blender has no default keymap items, so only that order can be tested there.
  - **Active checks:** `register` and `refresh` set the `active` of each of the extension's items from its binding's check, and Blender passes it on to the user's copy. A user's change to a binding that is switched off does not apply until it is switched on again, and is kept.
  - **Blender 4.5:** switching the extension off and on drops the user's changes to bindings of the extension's own operators. 5.0 and newer keep them. The tests edit a binding of a built-in operator for that reason.
- **The preferences UI.**
  - **The extension's `draw`:** the preferences class's `draw` calls `ui.draw_preferences(self, HOST, TABS)`, which draws the notices, then the row of tabs, then the selected tab.
  - **Standard tabs:** `ui.keymap_tab` and `ui.about_tab` build them.
  - **Settings:** an extension describes each setting in its `config` group with a `Toggle`, `Limit`, `Amount` or `Choice` from `preferences`, and declares the property with the matching builder, such as `toggle_property`. `ui.draw_settings` draws a section of them: a heading with an icon, then a box with a row for each setting, its label beside its value. A setting with no effect because of another setting's value is passed as `inactive`, and is greyed out.
  - **The About tab:** reads the tagline, license and copyright from the extension's `blender_manifest.toml`. Every extension shows the same links, with only the documentation URL taken from `Host`, and the same Patreon box with the extension's name in its message. The message is two fixed lines, because Blender's labels do not wrap and an estimate of how many characters fit depends on the user's font.
  - **The version:** only the preferences show the extension's version. Menus take their titles from `ui.menu_title`, which leaves it out. Panels go in the extension's own sidebar tab, named by `ui.sidebar_tab`, so their titles leave out the extension's name too.
