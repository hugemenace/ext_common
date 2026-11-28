# Changelog

## 1.22.3 — 2026-11-28

Maintenance release.

## 1.22.2 — 2026-11-24

### Bug Fixes

- Send each version's install beacon once when two Blender sessions run different versions

## 1.22.1 — 2026-11-23

### Bug Fixes

- Keep the fields a custom prediction file leaves out, and give new entries their defaults

## 1.22.0 — 2026-11-18

### Features

- Add app_handlers, which adds a handler to one of Blender's handler lists once

## 1.21.0 — 2026-11-17

### Features

- Add a decorator that reports an operator's unexpected error and cancels it
- Type each analyser stub's arrays with their dtype
- Add poll checks that ask the user to restart Blender if the native module did not load
- Add a shared operator that opens an extension's menu or pie menu
- Add helpers for shortcut letters and modifier key tooltips
- Add a check for Blender's Smooth by Angle modifier

### Bug Fixes

- Unregister a group's modules when one of them fails to register
- Give an extension enabled for one session its preferences
- Cancel the menu operator with a message if the menu does not exist

### Performance

- Speed up add-on start-up by finding module imports without parsing
- Load each module once when an add-on is enabled
- Find the extension's operators for usage stats without scanning every Blender type
- Load the certificates for usage stats only when sending them
- Skip reloading the shared modules when an extension is first loaded

## 1.20.0 — 2026-11-17

### Features

- Add an outside sculpt mode polling check

## 1.19.0 — 2026-11-16

### Features

- Add setting records with property builders, a settings section drawer and the shared prediction settings

## 1.18.1 — 2026-11-16

### Bug Fixes

- Only show the open system console button for failed predictions on Windows
- Predict select mirror for objects with left and right suffixes, and only when the mirrored object exists
- Show predictions off in an inline predictions list while predictions are turned off

## 1.18.0 — 2026-11-16

### Features

- Add the prediction analysers in a shared native crate
- Add the prediction engine for predict menus
- Add the mesh shape analyser
- Add the mesh intersection analyser
- Add edit mesh tokens for selections a tool can set lengths on
- Share reading the edit mesh into its analyser
- Draw the native module's state in the preferences
- Add a check for weighted normal modifiers

## 1.17.0 — 2026-11-11

### Features

- Parse units typed with a length or angle, such as 5mm or 1'6"

## 1.16.1 — 2026-11-11

### Bug Fixes

- Reload the shared modules when extension scripts are reloaded by Blender

## 1.16.0 — 2026-11-11

### Features

- Show ModalProgress in the status bar with a progress bar, the time elapsed and an estimate of the time left
- Add JobWatch to note Esc while a Blender job runs

## 1.15.0 — 2026-11-10

### Features

- Add prepare_directory to create an output folder and check that files can be written to it
- Add is_relative_to_unsaved_file to tell when a // path has no folder yet

## 1.14.0 — 2026-11-04

### Features

- Give every add-on the same About links and Patreon box, taking only the documentation URL from Host

## 1.13.0 — 2026-11-03

### Features

- Add menu_title and sidebar_tab, and drop versioned_title

## 1.12.1 — 2026-11-03

Maintenance release.

## 1.12.0 — 2026-11-02

### Features

- Add helpers that write triangle meshes and copy attributes through index maps

## 1.11.3 — 2026-10-30

### Performance

- Read loop triangles' vertices and polygons from flat arrays

## 1.11.2 — 2026-10-28

Maintenance release.

## 1.11.1 — 2026-10-27

### Bug Fixes

- Send usage counts again later when Cloudflare turns them away
- Send the usage counts left by a session that ended within the last day
- Count only the add-on's own menus in the usage stats

## 1.11.0 — 2026-10-27

### Features

- Send usage stats from prereleases and locally built zips to the staging service, and from formal releases to production

### Bug Fixes

- Drop usage counts the service rejects, and never treat a redirect as an accepted send

## 1.10.0 — 2026-10-26

### Features

- Count operator runs and menu opens and send anonymous usage stats, with a setting in the About tab

## 1.9.2 — 2026-10-24

### Bug Fixes

- Register nothing when another repository's copy of the add-on is already loaded, and ask the user to remove one

## 1.9.1 — 2026-10-24

### Bug Fixes

- Keep ModalProgress's timer annotation from Blender, which printed a traceback for each operator it registered

## 1.9.0 — 2026-10-23

### Features

- Add the select similar types each select mode accepts

## 1.8.0 — 2026-10-22

### Features

- Add object caches, select mode and linked group helpers, curve control points and time ago formatting

## 1.7.0 — 2026-10-21

### Features

- Add typed object data accessors, run_operator and stub-gap helpers

## 1.6.0 — 2026-10-21

### Features

- Add poll bundles for each mode, edit-mode objects and the active object

## 1.5.0 — 2026-10-20

### Features

- Let a preference switch key bindings on and off
- Add edge, UV selection and pose bone helpers

## 1.4.0 — 2026-10-18

### Features

- Add a mixin for a modal operator's progress bar, timer and status text

## 1.3.0 — 2026-10-18

### Features

- Allow a poll check's message to be built from the context

## 1.2.0 — 2026-10-17

### Features

- Add flat numpy readers for mesh data and temporary evaluated meshes
- Add image pixel and data image helpers
- Add non-uniform scale and single-object selection helpers
- Add phase profiling and peak memory
- Add the any-selected-mesh poll check and bundle

## 1.1.1 — 2026-10-17

Maintenance release.

## 1.1.0 — 2026-10-16

### Features

- Add plane, circle, polygon and arrangement geometry
- Add length and angle formatting in the scene's units
- Add mesh, object and material helpers
- Add edit-mode attribute and vertex group helpers
- Add modifier, boolean, lattice and node group helpers
- Add face, edge and vertex picking
- Add viewport drawing and overlay helpers

## 1.0.1 — 2026-10-16

Maintenance release.

## 1.0.0 — 2026-10-16

### Features

- Add automatic registration of groups and their modules
- Add the native module loader
- Add an error popup that shows the traceback's console and a support link
- Add OperatorResult for typing operator return values
- Add get_preferences for reading an add-on's preferences
- Add a preference store that saves preferences to a file
- Add poll checks, bundles and poll_with_message
- Add bootstrap with the version string and a restart gate for native add-ons
- Add keymaps with a declarative binding table and preference rows
- Add ui with preference tabs, an About tab and restart, reload and prerelease hints
