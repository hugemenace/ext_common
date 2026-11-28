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


# The analyzers in `crate`, which `register` adds to an extension's native module. They only exist in that module,
# so these declarations give them types for the extension's own stubs to import, and have no runtime definition.
if TYPE_CHECKING:
    import numpy as np

    from numpy.typing import NDArray
    from collections.abc import Sequence

    def strip_common_affixes(name: str) -> str: ...

    def levenshtein_distance(first: str, second: str) -> int: ...

    class ObjectAnalyzer:
        FLAG_SELECTED: int

        def set_objects(
            self,
            names: list[str],
            types: list[str],
            flags: NDArray[np.int32],
            dimensions_x: NDArray[np.float32],
            dimensions_y: NDArray[np.float32],
            dimensions_z: NDArray[np.float32],
            has_materials: NDArray[np.int32],
            has_modifiers: NDArray[np.int32],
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
        def analyze(self) -> list[str]: ...

    class EditMeshAnalyzer:
        MODE_VERTEX: int
        MODE_EDGE: int
        MODE_FACE: int

        def set_verts(self, co: NDArray[np.float32], select: NDArray[np.uint8]) -> None: ...

        def set_edges(
            self, verts: NDArray[np.int32], select: NDArray[np.uint8], seam: NDArray[np.uint8],
            sharp: NDArray[np.uint8], crease: NDArray[np.float32], bevel: NDArray[np.float32],
        ) -> None: ...

        def set_faces(
            self,
            select: NDArray[np.uint8],
            normals: NDArray[np.float32],
            loop_offsets: NDArray[np.int32],
            loop_edge_indices: NDArray[np.int32],
            loop_vert_indices: NDArray[np.int32],
        ) -> None: ...

        def set_active(self, vert_index: int, edge_index: int, face_index: int, vert_in_vertex_group: int) -> None: ...
        def set_mode(self, flags: int) -> None: ...
        def analyze(self) -> list[str]: ...

    class EditCurveAnalyzer:
        def set_spline_types(self, types: list[str]) -> None: ...

        def set_bezier(
            self,
            control_point_selection: NDArray[np.uint8],
            left_handle_selection: NDArray[np.uint8],
            right_handle_selection: NDArray[np.uint8],
            handle_encodings: NDArray[np.int32],
        ) -> None: ...

        def set_nurb_poly(self, select: NDArray[np.uint8]) -> None: ...

        def set_point_properties(
            self, radii: NDArray[np.float32], weights: NDArray[np.float32], tilts: NDArray[np.float32],
        ) -> None: ...

        def set_spline_points(self, point_counts: list[int], cyclic: list[bool]) -> None: ...

        def set_point_geometry(
            self, positions: NDArray[np.float32], left_handles: NDArray[np.float32], right_handles: NDArray[np.float32],
        ) -> None: ...

        def set_point_states(
            self, hidden: NDArray[np.uint8], reference_selected: NDArray[np.uint8], selected: NDArray[np.uint8],
        ) -> None: ...

        def set_object_matrix(self, matrix: Sequence[Sequence[float]]) -> None: ...
        def analyze(self) -> list[str]: ...

    class EditArmatureAnalyzer:
        def set_bones(
            self,
            names: list[str],
            select: NDArray[np.uint8],
            lengths: NDArray[np.float32],
            parent_indices: NDArray[np.int32],
            child_count: NDArray[np.int32],
            colors: list[str],
            shape_ids: list[str],
            collection_keys: list[str],
        ) -> None: ...

        def analyze(self) -> list[str]: ...

    class PoseArmatureAnalyzer:
        def set_bones(
            self,
            names: list[str],
            select: NDArray[np.uint8],
            lengths: NDArray[np.float32],
            parent_indices: NDArray[np.int32],
            child_count: NDArray[np.int32],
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

        def analyze(self) -> list[str]: ...

    class EditLatticeAnalyzer:
        def set_points(self, select: NDArray[np.uint8]) -> None: ...
        def set_dimensions(self, u: int, v: int, w: int) -> None: ...
        def analyze(self) -> list[str]: ...

    class EditUvAnalyzer:
        MODE_VERTEX: int
        MODE_EDGE: int
        MODE_FACE: int
        MODE_ISLAND: int
        MODE_SYNC: int

        def set_loops(
            self,
            vert_indices: NDArray[np.int32],
            edge_indices: NDArray[np.int32],
            uvs: NDArray[np.float32],
            positions: NDArray[np.float32],
            vert_select: NDArray[np.uint8],
            edge_select: NDArray[np.uint8],
            pins: NDArray[np.uint8],
        ) -> None: ...

        def set_faces(self, select: NDArray[np.uint8], loop_offsets: NDArray[np.int32]) -> None: ...
        def set_mode(self, flags: int) -> None: ...
        def analyze(self) -> list[str]: ...

    # Each selected mesh is added, and `analyze` gives the shape tokens that every mesh added has.
    class MeshShapeAnalyzer:
        def add_mesh(
            self,
            positions: NDArray[np.float32],
            edges: NDArray[np.int32],
            corner_verts: NDArray[np.int32],
            corner_edges: NDArray[np.int32],
            face_count: int,
        ) -> None: ...

        def analyze(self) -> list[str]: ...

    # The active mesh is set first, then each other selected mesh is added, each with its world matrix.
    class MeshIntersectionAnalyzer:
        def set_active(
            self, positions: NDArray[np.float32], corner_verts: NDArray[np.int32], face_starts: NDArray[np.int32],
            matrix: NDArray[np.float64],
        ) -> None: ...

        def add_mesh(
            self, positions: NDArray[np.float32], corner_verts: NDArray[np.int32], face_starts: NDArray[np.int32],
            matrix: NDArray[np.float64],
        ) -> None: ...

        def analyze(self) -> list[str]: ...
