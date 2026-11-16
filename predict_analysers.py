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


from typing import TYPE_CHECKING


# The analysers in `crate`, which `register` adds to an add-on's native module. They only exist in that module,
# so these declarations give them types for the add-on's own stubs to import, and have no runtime definition.
if TYPE_CHECKING:
    from typing import Any
    from collections.abc import Sequence

    def strip_common_affixes(name: str) -> str: ...

    def levenshtein_distance(first: str, second: str) -> int: ...

    # Array arguments are NumPy arrays of the dtype named in the Rust signature.
    class ObjectAnalyser:
        FLAG_SELECTED: int

        def set_objects(
            self,
            names: list[str],
            types: list[str],
            flags: Any,
            dimensions_x: Any,
            dimensions_y: Any,
            dimensions_z: Any,
            has_materials: Any,
            has_modifiers: Any,
        ) -> None: ...

        def set_scene(self, has_active_camera: bool) -> None: ...
        def set_active_index(self, index: int) -> None: ...

        def set_active_data(
            self,
            light_type: str,
            has_materials: bool,
            data_users: int,
            dimension_x: float,
            dimension_y: float,
            dimension_z: float,
        ) -> None: ...

        def set_active_hierarchy(
            self,
            children: int,
            children_have_children: bool,
            has_parent: bool,
            parent_has_parent: bool,
            sibling_count: int,
        ) -> None: ...

        def set_active_location(self, x: float, y: float, z: float) -> None: ...
        def set_active_rotation(self, mode: str, w: float, x: float, y: float, z: float) -> None: ...
        def set_active_scale(self, x: float, y: float, z: float) -> None: ...
        def set_active_collection(self, in_collection: bool) -> None: ...
        def set_active_constraints(self, keys: list[str]) -> None: ...
        def set_active_modifiers(self, keys: list[str]) -> None: ...
        def analyse(self) -> list[str]: ...

    class EditMeshAnalyser:
        MODE_VERTEX: int
        MODE_EDGE: int
        MODE_FACE: int

        def set_verts(self, co: Any, select: Any) -> None: ...
        def set_edges(self, verts: Any, select: Any, seam: Any, sharp: Any, crease: Any, bevel: Any) -> None: ...

        def set_faces(
            self,
            select: Any,
            normals: Any,
            loop_offsets: Any,
            loop_edge_indices: Any,
            loop_vert_indices: Any,
        ) -> None: ...

        def set_active(self, vert_index: int, edge_index: int, face_index: int, vert_in_vertex_group: int) -> None: ...
        def set_mode(self, flags: int) -> None: ...
        def analyse(self) -> list[str]: ...

    class EditCurveAnalyser:
        def set_spline_types(self, types: list[str]) -> None: ...

        def set_bezier(
            self, control_point_selection: Any, left_handle_selection: Any, right_handle_selection: Any,
            handle_encodings: Any,
        ) -> None: ...

        def set_nurb_poly(self, select: Any) -> None: ...
        def set_point_properties(self, radii: Any, weights: Any, tilts: Any) -> None: ...
        def set_spline_points(self, point_counts: list[int], cyclic: list[bool]) -> None: ...
        def set_point_geometry(self, positions: Any, left_handles: Any, right_handles: Any) -> None: ...
        def set_point_states(self, hidden: Any, reference_selected: Any, selected: Any) -> None: ...
        def set_object_matrix(self, matrix: Sequence[Sequence[float]]) -> None: ...
        def analyse(self) -> list[str]: ...

    class EditArmatureAnalyser:
        def set_bones(
            self,
            names: list[str],
            select: Any,
            lengths: Any,
            parent_indices: Any,
            child_count: Any,
            colors: list[str],
            shape_ids: list[str],
            collection_keys: list[str],
        ) -> None: ...

        def analyse(self) -> list[str]: ...

    class PoseArmatureAnalyser:
        def set_bones(
            self,
            names: list[str],
            select: Any,
            lengths: Any,
            parent_indices: Any,
            child_count: Any,
            colors: list[str],
            shape_ids: list[str],
            collection_keys: list[str],
        ) -> None: ...

        def set_active_pose(
            self,
            rotation_mode: str,
            rotation_w: float,
            rotation_x: float,
            rotation_y: float,
            rotation_z: float,
            scale_x: float,
            scale_y: float,
            scale_z: float,
        ) -> None: ...

        def analyse(self) -> list[str]: ...

    class EditLatticeAnalyser:
        def set_points(self, select: Any) -> None: ...
        def set_dimensions(self, u: int, v: int, w: int) -> None: ...
        def analyse(self) -> list[str]: ...

    class EditUvAnalyser:
        MODE_VERTEX: int
        MODE_EDGE: int
        MODE_FACE: int
        MODE_ISLAND: int
        MODE_SYNC: int

        def set_loops(
            self,
            vert_indices: Any,
            edge_indices: Any,
            uvs: Any,
            positions: Any,
            vert_select: Any,
            edge_select: Any,
            pins: Any,
        ) -> None: ...

        def set_faces(self, select: Any, loop_offsets: Any) -> None: ...
        def set_mode(self, flags: int) -> None: ...
        def analyse(self) -> list[str]: ...

    # Each selected mesh is added, and `analyse` gives the shape tokens that every mesh added has.
    class MeshShapeAnalyser:
        def add_mesh(
            self,
            positions: Any,
            edges: Any,
            corner_verts: Any,
            corner_edges: Any,
            face_count: int,
        ) -> None: ...

        def analyse(self) -> list[str]: ...

    # The active mesh is set first, then each other selected mesh is added, each with its world matrix.
    class MeshIntersectionAnalyser:
        def set_active(self, positions: Any, corner_verts: Any, face_starts: Any, matrix: Any) -> None: ...
        def add_mesh(self, positions: Any, corner_verts: Any, face_starts: Any, matrix: Any) -> None: ...
        def analyse(self) -> list[str]: ...
