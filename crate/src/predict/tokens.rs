//
//     ▗ ▐▖  ▂▏  ▃▅ ▄▇▛▀▔
//    ▕█▁█▏▟▘▓▌▗▓▀▁ █▙▅▏
//    ▟█▜▓▕█▕█▘▓▘▝▒▏█▒▃▄▖ ▂           ▁  ▂▂▃▅▆▇▛
//    ▟▌▟▌▕█▓▀ ▜▅▆▛ ▀▀▔▔ ▟▓▏  ▅▅   ▄▇█▓▀▐██▛▀▀▔
//    ▔▏▓▘▕▃   ▁▂▂▄▄ ▃  ▗█▛  ▟█▓ ▕██▀▔  ▓█▂▃▖
//   ▗▆▖  ▓█▏▗▇█▒▛▀▔▐█▙ ▟▓▏ ▟█▜█▂▟█▏    ██▀▀▔
//   ███▏▟██▏▟█▒▂▂  ▓██▌█▛▗▆███▒▛▜█▄▂▂▃▃█▙▄▄▄▄▏
//  ▗██▒▓███▏██▓▛▘ ▕█████▌▐█▀▔▐█▙ ▀▜▓▛▀▔▀▀▀▀▔▔
//  ▟█▘██▛▓█▏█▙▂▂▃▃▕██░██▏▝▘  ▕██
//  █▌ ▝▘ ██▏▜▛▛▀▀▔ ▔▔ ▐█▏
//  ▝▏    ▜█▖
//        ▝█▏
//
// Extension Common: Shared runtime code for Huge Menace's Blender extensions
// Copyright (C) 2026 Tristan S. & Ian J. (Huge Menace)
// ~~~

pub const SELECTION_NONE: &str = "SELECTION::NONE";
pub const SELECTION_ANY: &str = "SELECTION::ANY";
pub const SELECTION_SINGLE: &str = "SELECTION::SINGLE";
pub const SELECTION_MULTIPLE: &str = "SELECTION::MULTIPLE";
// Exactly two objects are selected, for tools that take at most two.
pub const SELECTION_PAIR: &str = "SELECTION::PAIR";
// No other selected element is next to the active element.
pub const SELECTION_ISOLATED_TARGET: &str = "SELECTION::ISOLATED_TARGET";
// Exactly two vertices are selected, and no edge joins them.
pub const SELECTION_ISOLATED_VERTEX_PAIR: &str = "SELECTION::ISOLATED_VERTEX_PAIR";
// Three or more vertices are selected, and no edge joins any two of them.
pub const SELECTION_ISOLATED_VERTEX_GROUP: &str = "SELECTION::ISOLATED_VERTEX_GROUP";
// Two selected vertices are closer than 0.1 mm.
pub const SELECTION_HAS_VERTEX_OVERLAPS: &str = "SELECTION::HAS_VERTEX_OVERLAPS";
pub const SELECTION_ALL: &str = "SELECTION::ALL";
pub const SELECTION_SUBSET: &str = "SELECTION::SUBSET";

pub const SCENE_HAS_CAMERAS: &str = "SCENE::HAS_CAMERAS";
pub const SCENE_HAS_ACTIVE_CAMERA: &str = "SCENE::HAS_ACTIVE_CAMERA";
pub const SCENE_HAS_LIGHTS: &str = "SCENE::HAS_LIGHTS";
// There is no active object, and the name of an object contains `_high` or `_low`, in any case.
pub const SCENE_HAS_HIGH_LOW_LODS: &str = "SCENE::HAS_HIGH_LOW_LODS";
// Another object's name is similar to the active object's, once their affixes are stripped.
pub const SCENE_HAS_SIMILAR_NAMES_TO_TARGET: &str = "SCENE::HAS_SIMILAR_NAMES_TO_TARGET";
// An object other than the active one has a size on at least one axis.
pub const SCENE_HAS_OBJECT_DIMENSIONS: &str = "SCENE::HAS_OBJECT_DIMENSIONS";
// An object other than the active one has a size on all three axes.
pub const SCENE_HAS_OBJECT_VOLUMES: &str = "SCENE::HAS_OBJECT_VOLUMES";
// An object other than the active one has a material slot.
pub const SCENE_HAS_OBJECT_MATERIALS: &str = "SCENE::HAS_OBJECT_MATERIALS";

// The object counts are of the objects visible in the view layer.
pub const OBJECTS_HAS_SINGLE_OBJECT: &str = "OBJECTS::HAS_SINGLE_OBJECT";
pub const OBJECTS_HAS_MULTIPLE_OBJECTS: &str = "OBJECTS::HAS_MULTIPLE_OBJECTS";

pub const OBJECTS_TARGET_HAS_MATERIALS: &str = "OBJECTS::TARGET_HAS_MATERIALS";
// Another object also uses the active object's data.
pub const OBJECTS_TARGET_HAS_SHARED_DATA: &str = "OBJECTS::TARGET_HAS_SHARED_DATA";
// The active object has a size on at least one axis.
pub const OBJECTS_TARGET_HAS_DIMENSIONS: &str = "OBJECTS::TARGET_HAS_DIMENSIONS";
// The active object has a size on all three axes.
pub const OBJECTS_TARGET_HAS_VOLUME: &str = "OBJECTS::TARGET_HAS_VOLUME";
// The active object's name starts with `L.` or `R.`, in either case.
pub const OBJECTS_TARGET_HAS_MIRROR_AFFIX: &str = "OBJECTS::TARGET_HAS_MIRROR_AFFIX";
// The active object's name contains `_high`, in any case.
pub const OBJECTS_TARGET_HAS_HIGH_LOD_AFFIX: &str = "OBJECTS::TARGET_HAS_HIGH_LOD_AFFIX";
// The active object's name contains `_low`, in any case.
pub const OBJECTS_TARGET_HAS_LOW_LOD_AFFIX: &str = "OBJECTS::TARGET_HAS_LOW_LOD_AFFIX";
// The active object's location is not zero.
pub const OBJECTS_TARGET_HAS_TRANSLATION: &str = "OBJECTS::TARGET_HAS_TRANSLATION";
pub const OBJECTS_TARGET_HAS_ROTATION: &str = "OBJECTS::TARGET_HAS_ROTATION";
pub const OBJECTS_TARGET_HAS_SCALE: &str = "OBJECTS::TARGET_HAS_SCALE";
pub const OBJECTS_SELECTION_HAS_MODIFIERS: &str = "OBJECTS::SELECTION_HAS_MODIFIERS";
// The active object is in a collection other than the scene collection.
pub const OBJECTS_TARGET_IN_COLLECTION: &str = "OBJECTS::TARGET_IN_COLLECTION";

// The active object has a constraint of each type whose target is an object visible in the view layer.
pub const OBJECTS_TARGET_HAS_CONSTRAINT_FOLLOW_TRACK_CAMERA: &str =
    "OBJECTS::TARGET_HAS_CONSTRAINT_FOLLOW_TRACK_CAMERA";
pub const OBJECTS_TARGET_HAS_CONSTRAINT_FOLLOW_TRACK_DEPTH_OBJECT: &str =
    "OBJECTS::TARGET_HAS_CONSTRAINT_FOLLOW_TRACK_DEPTH_OBJECT";
pub const OBJECTS_TARGET_HAS_CONSTRAINT_OBJECT_SOLVER_CAMERA: &str =
    "OBJECTS::TARGET_HAS_CONSTRAINT_OBJECT_SOLVER_CAMERA";
pub const OBJECTS_TARGET_HAS_CONSTRAINT_COPY_LOCATION_TARGET: &str =
    "OBJECTS::TARGET_HAS_CONSTRAINT_COPY_LOCATION_TARGET";
pub const OBJECTS_TARGET_HAS_CONSTRAINT_COPY_ROTATION_TARGET: &str =
    "OBJECTS::TARGET_HAS_CONSTRAINT_COPY_ROTATION_TARGET";
pub const OBJECTS_TARGET_HAS_CONSTRAINT_COPY_SCALE_TARGET: &str = "OBJECTS::TARGET_HAS_CONSTRAINT_COPY_SCALE_TARGET";
pub const OBJECTS_TARGET_HAS_CONSTRAINT_COPY_TRANSFORMS_TARGET: &str =
    "OBJECTS::TARGET_HAS_CONSTRAINT_COPY_TRANSFORMS_TARGET";
pub const OBJECTS_TARGET_HAS_CONSTRAINT_LIMIT_DISTANCE_TARGET: &str =
    "OBJECTS::TARGET_HAS_CONSTRAINT_LIMIT_DISTANCE_TARGET";
pub const OBJECTS_TARGET_HAS_CONSTRAINT_TRANSFORM_TARGET: &str = "OBJECTS::TARGET_HAS_CONSTRAINT_TRANSFORM_TARGET";
pub const OBJECTS_TARGET_HAS_CONSTRAINT_CLAMP_TO_TARGET: &str = "OBJECTS::TARGET_HAS_CONSTRAINT_CLAMP_TO_TARGET";
pub const OBJECTS_TARGET_HAS_CONSTRAINT_DAMPED_TRACK_TARGET: &str =
    "OBJECTS::TARGET_HAS_CONSTRAINT_DAMPED_TRACK_TARGET";
pub const OBJECTS_TARGET_HAS_CONSTRAINT_LOCKED_TRACK_TARGET: &str =
    "OBJECTS::TARGET_HAS_CONSTRAINT_LOCKED_TRACK_TARGET";
pub const OBJECTS_TARGET_HAS_CONSTRAINT_STRETCH_TO_TARGET: &str = "OBJECTS::TARGET_HAS_CONSTRAINT_STRETCH_TO_TARGET";
pub const OBJECTS_TARGET_HAS_CONSTRAINT_TRACK_TO_TARGET: &str = "OBJECTS::TARGET_HAS_CONSTRAINT_TRACK_TO_TARGET";
pub const OBJECTS_TARGET_HAS_CONSTRAINT_ACTION_TARGET: &str = "OBJECTS::TARGET_HAS_CONSTRAINT_ACTION_TARGET";
pub const OBJECTS_TARGET_HAS_CONSTRAINT_CHILD_OF_TARGET: &str = "OBJECTS::TARGET_HAS_CONSTRAINT_CHILD_OF_TARGET";
pub const OBJECTS_TARGET_HAS_CONSTRAINT_FLOOR_TARGET: &str = "OBJECTS::TARGET_HAS_CONSTRAINT_FLOOR_TARGET";
pub const OBJECTS_TARGET_HAS_CONSTRAINT_FOLLOW_PATH_TARGET: &str = "OBJECTS::TARGET_HAS_CONSTRAINT_FOLLOW_PATH_TARGET";
// New in Blender 5.0.
pub const OBJECTS_TARGET_HAS_CONSTRAINT_GEOMETRY_ATTRIBUTE_TARGET: &str =
    "OBJECTS::TARGET_HAS_CONSTRAINT_GEOMETRY_ATTRIBUTE_TARGET";
pub const OBJECTS_TARGET_HAS_CONSTRAINT_PIVOT_TARGET: &str = "OBJECTS::TARGET_HAS_CONSTRAINT_PIVOT_TARGET";
pub const OBJECTS_TARGET_HAS_CONSTRAINT_SHRINKWRAP_TARGET: &str = "OBJECTS::TARGET_HAS_CONSTRAINT_SHRINKWRAP_TARGET";

// The active object has a modifier of each type whose object is visible in the view layer.
pub const OBJECTS_TARGET_HAS_MOD_ARRAY_OFFSET_OBJECT: &str = "OBJECTS::TARGET_HAS_MOD_ARRAY_OFFSET_OBJECT";
pub const OBJECTS_TARGET_HAS_MOD_BOOLEAN_OBJECT: &str = "OBJECTS::TARGET_HAS_MOD_BOOLEAN_OBJECT";
pub const OBJECTS_TARGET_HAS_MOD_CAST_OBJECT: &str = "OBJECTS::TARGET_HAS_MOD_CAST_OBJECT";
pub const OBJECTS_TARGET_HAS_MOD_CURVE_OBJECT: &str = "OBJECTS::TARGET_HAS_MOD_CURVE_OBJECT";
pub const OBJECTS_TARGET_HAS_MOD_HOOK_OBJECT: &str = "OBJECTS::TARGET_HAS_MOD_HOOK_OBJECT";
pub const OBJECTS_TARGET_HAS_MOD_LATTICE_OBJECT: &str = "OBJECTS::TARGET_HAS_MOD_LATTICE_OBJECT";
pub const OBJECTS_TARGET_HAS_MOD_MESH_DEFORM_OBJECT: &str = "OBJECTS::TARGET_HAS_MOD_MESH_DEFORM_OBJECT";
pub const OBJECTS_TARGET_HAS_MOD_MIRROR_OBJECT: &str = "OBJECTS::TARGET_HAS_MOD_MIRROR_OBJECT";
pub const OBJECTS_TARGET_HAS_MOD_NORMAL_EDIT_TARGET: &str = "OBJECTS::TARGET_HAS_MOD_NORMAL_EDIT_TARGET";
pub const OBJECTS_TARGET_HAS_MOD_SCREW_AXIS_OBJECT: &str = "OBJECTS::TARGET_HAS_MOD_SCREW_AXIS_OBJECT";
pub const OBJECTS_TARGET_HAS_MOD_SHRINKWRAP_TARGET: &str = "OBJECTS::TARGET_HAS_MOD_SHRINKWRAP_TARGET";
pub const OBJECTS_TARGET_HAS_MOD_SIMPLE_DEFORM_ORIGIN: &str = "OBJECTS::TARGET_HAS_MOD_SIMPLE_DEFORM_ORIGIN";
pub const OBJECTS_TARGET_HAS_MOD_SURFACE_DEFORM_TARGET: &str = "OBJECTS::TARGET_HAS_MOD_SURFACE_DEFORM_TARGET";
pub const OBJECTS_TARGET_HAS_MOD_VOLUME_TO_MESH_OBJECT: &str = "OBJECTS::TARGET_HAS_MOD_VOLUME_TO_MESH_OBJECT";
pub const OBJECTS_TARGET_HAS_MOD_WARP_FROM_OBJECT: &str = "OBJECTS::TARGET_HAS_MOD_WARP_FROM_OBJECT";
pub const OBJECTS_TARGET_HAS_MOD_WARP_TO_OBJECT: &str = "OBJECTS::TARGET_HAS_MOD_WARP_TO_OBJECT";
pub const OBJECTS_TARGET_HAS_MOD_WAVE_START_OBJECT: &str = "OBJECTS::TARGET_HAS_MOD_WAVE_START_OBJECT";

pub const OBJECTS_TARGET_IS_TYPE_ARMATURE: &str = "OBJECTS::TARGET_IS_TYPE_ARMATURE";
pub const OBJECTS_TARGET_IS_TYPE_CAMERA: &str = "OBJECTS::TARGET_IS_TYPE_CAMERA";
pub const OBJECTS_TARGET_IS_TYPE_CURVE: &str = "OBJECTS::TARGET_IS_TYPE_CURVE";
pub const OBJECTS_TARGET_IS_TYPE_CURVES: &str = "OBJECTS::TARGET_IS_TYPE_CURVES";
pub const OBJECTS_TARGET_IS_TYPE_EMPTY: &str = "OBJECTS::TARGET_IS_TYPE_EMPTY";
pub const OBJECTS_TARGET_IS_TYPE_FONT: &str = "OBJECTS::TARGET_IS_TYPE_FONT";
pub const OBJECTS_TARGET_IS_TYPE_GREASEPENCIL: &str = "OBJECTS::TARGET_IS_TYPE_GREASEPENCIL";
pub const OBJECTS_TARGET_IS_TYPE_LATTICE: &str = "OBJECTS::TARGET_IS_TYPE_LATTICE";
pub const OBJECTS_TARGET_IS_TYPE_LIGHT: &str = "OBJECTS::TARGET_IS_TYPE_LIGHT";
pub const OBJECTS_TARGET_IS_TYPE_LIGHT_PROBE: &str = "OBJECTS::TARGET_IS_TYPE_LIGHT_PROBE";
pub const OBJECTS_TARGET_IS_TYPE_MESH: &str = "OBJECTS::TARGET_IS_TYPE_MESH";
pub const OBJECTS_TARGET_IS_TYPE_META: &str = "OBJECTS::TARGET_IS_TYPE_META";
pub const OBJECTS_TARGET_IS_TYPE_POINTCLOUD: &str = "OBJECTS::TARGET_IS_TYPE_POINTCLOUD";
pub const OBJECTS_TARGET_IS_TYPE_SPEAKER: &str = "OBJECTS::TARGET_IS_TYPE_SPEAKER";
pub const OBJECTS_TARGET_IS_TYPE_SURFACE: &str = "OBJECTS::TARGET_IS_TYPE_SURFACE";
pub const OBJECTS_TARGET_IS_TYPE_VOLUME: &str = "OBJECTS::TARGET_IS_TYPE_VOLUME";

pub const OBJECTS_TARGET_IS_TYPE_LIGHT_AREA: &str = "OBJECTS::TARGET_IS_TYPE_LIGHT_AREA";
pub const OBJECTS_TARGET_IS_TYPE_LIGHT_POINT: &str = "OBJECTS::TARGET_IS_TYPE_LIGHT_POINT";
pub const OBJECTS_TARGET_IS_TYPE_LIGHT_SPOT: &str = "OBJECTS::TARGET_IS_TYPE_LIGHT_SPOT";
pub const OBJECTS_TARGET_IS_TYPE_LIGHT_SUN: &str = "OBJECTS::TARGET_IS_TYPE_LIGHT_SUN";

pub const HIERARCHY_TARGET_HAS_CHILDREN: &str = "HIERARCHY::TARGET_HAS_CHILDREN";
// The active object has grandchildren.
pub const HIERARCHY_TARGET_HAS_DESCENDANTS: &str = "HIERARCHY::TARGET_HAS_DESCENDANTS";
pub const HIERARCHY_TARGET_HAS_SIBLINGS: &str = "HIERARCHY::TARGET_HAS_SIBLINGS";
pub const HIERARCHY_TARGET_HAS_PARENT: &str = "HIERARCHY::TARGET_HAS_PARENT";
// The active object has a grandparent.
pub const HIERARCHY_TARGET_HAS_ANCESTORS: &str = "HIERARCHY::TARGET_HAS_ANCESTORS";
// Given with `HIERARCHY_TARGET_HAS_ANCESTORS`, since only then is the root of the hierarchy above the parent.
pub const HIERARCHY_TARGET_HAS_ROOT: &str = "HIERARCHY::TARGET_HAS_ROOT";
// The active object has siblings, ancestors, grandchildren, or both a parent and children.
pub const HIERARCHY_TARGET_HAS_FAMILY: &str = "HIERARCHY::TARGET_HAS_FAMILY";

pub const MESH_HAS_SINGLE_VERTEX: &str = "MESH::HAS_SINGLE_VERTEX";
pub const MESH_HAS_MULTIPLE_VERTICES: &str = "MESH::HAS_MULTIPLE_VERTICES";
pub const MESH_HAS_SINGLE_EDGE: &str = "MESH::HAS_SINGLE_EDGE";
pub const MESH_HAS_MULTIPLE_EDGES: &str = "MESH::HAS_MULTIPLE_EDGES";
pub const MESH_HAS_SINGLE_FACE: &str = "MESH::HAS_SINGLE_FACE";
pub const MESH_HAS_MULTIPLE_FACES: &str = "MESH::HAS_MULTIPLE_FACES";

pub const MESH_IS_VERTEX_MODE: &str = "MESH::IS_VERTEX_MODE";
pub const MESH_IS_EDGE_MODE: &str = "MESH::IS_EDGE_MODE";
pub const MESH_IS_FACE_MODE: &str = "MESH::IS_FACE_MODE";
pub const MESH_HAS_SELECTED_VERTICES: &str = "MESH::HAS_SELECTED_VERTICES";
pub const MESH_HAS_SELECTED_EDGES: &str = "MESH::HAS_SELECTED_EDGES";
pub const MESH_HAS_SELECTED_FACES: &str = "MESH::HAS_SELECTED_FACES";
pub const MESH_HAS_LOOSE_VERTICES: &str = "MESH::HAS_LOOSE_VERTICES";
pub const MESH_HAS_LOOSE_EDGES: &str = "MESH::HAS_LOOSE_EDGES";
// A face shares none of its edges with another face.
pub const MESH_HAS_LOOSE_FACES: &str = "MESH::HAS_LOOSE_FACES";
// An edge has exactly one face. It is only given if there is no active edge.
pub const MESH_HAS_NAKED_EDGES: &str = "MESH::HAS_NAKED_EDGES";
// A face has an edge that belongs to more than two faces.
pub const MESH_HAS_INTERIOR_FACES: &str = "MESH::HAS_INTERIOR_FACES";
pub const MESH_HAS_EDGE_CREASES: &str = "MESH::HAS_EDGE_CREASES";
pub const MESH_HAS_EDGE_BEVELS: &str = "MESH::HAS_EDGE_BEVELS";
pub const MESH_HAS_EDGE_SEAMS: &str = "MESH::HAS_EDGE_SEAMS";
pub const MESH_HAS_EDGE_SHARPS: &str = "MESH::HAS_EDGE_SHARPS";
// An edge has a crease, bevel weight, seam or sharp mark.
pub const MESH_HAS_EDGE_MARKS: &str = "MESH::HAS_EDGE_MARKS";
pub const MESH_HAS_TRIANGLES: &str = "MESH::HAS_TRIANGLES";
pub const MESH_HAS_QUADS: &str = "MESH::HAS_QUADS";
pub const MESH_HAS_NGONS: &str = "MESH::HAS_NGONS";
// A selected vertex or edge can be dissolved.
pub const MESH_SELECTION_HAS_DISSOLVABLE: &str = "MESH::SELECTION_HAS_DISSOLVABLE";
// A selected closed loop is convex and its corners are not all the same angle, so LoopTools' Circle would change it.
pub const MESH_SELECTION_IS_CIRCULARIZABLE: &str = "MESH::SELECTION_IS_CIRCULARIZABLE";
// The selection is a single closed loop of three or more edges
// that `mesh.fill` can fill: wire edges, or the border of a hole.
pub const MESH_SELECTION_IS_FILLABLE: &str = "MESH::SELECTION_IS_FILLABLE";
// The selection is one that `mesh.fill_grid` can fill: a loop as for `MESH_SELECTION_IS_FILLABLE`, two chains whose
// ends are joined by edges with at most one face, or a connected patch of faces with a single closed boundary.
pub const MESH_SELECTION_IS_GRID_FILLABLE: &str = "MESH::SELECTION_IS_GRID_FILLABLE";

pub const VERTICES_SELECTION_HAS_CONNECTED_VERTICES: &str = "VERTICES::SELECTION_HAS_CONNECTED_VERTICES";
pub const VERTICES_TARGET_IN_VERTEX_GROUP: &str = "VERTICES::TARGET_IN_VERTEX_GROUP";
// Another vertex is at the active vertex's position with that axis's coordinate negated.
pub const VERTICES_TARGET_HAS_MIRROR_X: &str = "VERTICES::TARGET_HAS_MIRROR_X";
pub const VERTICES_TARGET_HAS_MIRROR_Y: &str = "VERTICES::TARGET_HAS_MIRROR_Y";
pub const VERTICES_TARGET_HAS_MIRROR_Z: &str = "VERTICES::TARGET_HAS_MIRROR_Z";
// The active vertex has an edge with no faces.
pub const VERTICES_TARGET_HAS_WIRE_EDGES: &str = "VERTICES::TARGET_HAS_WIRE_EDGES";
// The active vertex has no edges, or has an edge with no faces.
pub const VERTICES_TARGET_IS_NAKED_VERTEX: &str = "VERTICES::TARGET_IS_NAKED_VERTEX";
// The active vertex has edges, and each of them has a face.
pub const VERTICES_TARGET_IS_MANIFOLD_VERTEX: &str = "VERTICES::TARGET_IS_MANIFOLD_VERTEX";
// The active vertex has no edges.
pub const VERTICES_TARGET_IS_STANDALONE_VERTEX: &str = "VERTICES::TARGET_IS_STANDALONE_VERTEX";
// A selected vertex has exactly two edges, which bend by no more than `DISSOLVE_ANGLE_RADIANS`.
pub const VERTICES_SELECTION_HAS_DISSOLVABLE: &str = "VERTICES::SELECTION_HAS_DISSOLVABLE";
// Exactly two vertices are selected, and they are not in the same position.
pub const VERTICES_SELECTION_IS_NON_COINCIDENT_PAIR: &str = "VERTICES::SELECTION_IS_NON_COINCIDENT_PAIR";

pub const EDGES_SELECTION_HAS_CONNECTED_EDGES: &str = "EDGES::SELECTION_HAS_CONNECTED_EDGES";
// Two or more edges are selected, and their lengths are the same to 0.1 mm.
pub const EDGES_SELECTION_HAS_UNIFORM_LENGTHS: &str = "EDGES::SELECTION_HAS_UNIFORM_LENGTHS";
pub const EDGES_SELECTION_HAS_VARIED_LENGTHS: &str = "EDGES::SELECTION_HAS_VARIED_LENGTHS";
// A connected group of selected edges is a closed loop.
pub const EDGES_SELECTION_HAS_EDGE_LOOPS: &str = "EDGES::SELECTION_HAS_EDGE_LOOPS";
// The selection is a single closed loop.
pub const EDGES_SELECTION_IS_EDGE_LOOP: &str = "EDGES::SELECTION_IS_EDGE_LOOP";
// Every connected group of selected edges is a closed loop.
pub const EDGES_SELECTION_IS_EDGE_LOOPS: &str = "EDGES::SELECTION_IS_EDGE_LOOPS";
// Every connected group of selected edges is one complete quad loop of two or more edges.
pub const EDGES_SELECTION_IS_QUAD_EDGE_LOOPS: &str = "EDGES::SELECTION_IS_QUAD_EDGE_LOOPS";
// A connected group of selected edges is an open chain.
pub const EDGES_SELECTION_HAS_EDGE_CHAINS: &str = "EDGES::SELECTION_HAS_EDGE_CHAINS";
// The selection is a single open chain.
pub const EDGES_SELECTION_IS_EDGE_CHAIN: &str = "EDGES::SELECTION_IS_EDGE_CHAIN";
// Every connected group of selected edges is an open chain.
pub const EDGES_SELECTION_IS_EDGE_CHAINS: &str = "EDGES::SELECTION_IS_EDGE_CHAINS";
// A connected group of selected edges outlines a patch of faces, as `collect_edge_loop_boundary_tokens` describes.
pub const EDGES_SELECTION_HAS_EDGE_LOOP_BOUNDARIES: &str = "EDGES::SELECTION_HAS_EDGE_LOOP_BOUNDARIES";
// Every connected group of selected edges outlines a patch of faces.
pub const EDGES_SELECTION_IS_EDGE_LOOP_BOUNDARIES: &str = "EDGES::SELECTION_IS_EDGE_LOOP_BOUNDARIES";
pub const EDGES_TARGET_HAS_CREASE: &str = "EDGES::TARGET_HAS_CREASE";
pub const EDGES_TARGET_HAS_BEVEL: &str = "EDGES::TARGET_HAS_BEVEL";
pub const EDGES_TARGET_HAS_SEAM: &str = "EDGES::TARGET_HAS_SEAM";
pub const EDGES_TARGET_HAS_SHARP: &str = "EDGES::TARGET_HAS_SHARP";
// The active edge has exactly one face.
pub const EDGES_TARGET_IS_NAKED_EDGE: &str = "EDGES::TARGET_IS_NAKED_EDGE";
// The active edge has one face, or looks sharp as for `EDGES_TARGET_IS_FAUX_SHARP_EDGE`.
pub const EDGES_TARGET_IS_BOUNDARY_EDGE: &str = "EDGES::TARGET_IS_BOUNDARY_EDGE";
// The active edge's two faces meet at `DIHEDRAL_MIN_RADIANS` or more, so it looks sharp without being marked sharp.
pub const EDGES_TARGET_IS_FAUX_SHARP_EDGE: &str = "EDGES::TARGET_IS_FAUX_SHARP_EDGE";
// Other selected edges touch only one end of the active edge.
pub const EDGES_TARGET_IS_DANGLING_EDGE: &str = "EDGES::TARGET_IS_DANGLING_EDGE";
pub const EDGES_TARGET_IS_FACELESS_EDGE: &str = "EDGES::TARGET_IS_FACELESS_EDGE";
// The active edge has exactly two faces.
pub const EDGES_TARGET_IS_MANIFOLD_EDGE: &str = "EDGES::TARGET_IS_MANIFOLD_EDGE";
// The active edge has three or more faces.
pub const EDGES_TARGET_IS_NON_MANIFOLD_EDGE: &str = "EDGES::TARGET_IS_NON_MANIFOLD_EDGE";
// The active edge has two or more faces.
pub const EDGES_TARGET_IS_SHARED_EDGE: &str = "EDGES::TARGET_IS_SHARED_EDGE";
// The selection is exactly two connected groups, both loops or both chains, as Bridge Edge Loops needs.
pub const EDGES_SELECTION_HAS_BRIDGE_ENDS: &str = "EDGES::SELECTION_HAS_BRIDGE_ENDS";
// An edge joins the active edge's vertices mirrored on that axis.
pub const EDGES_TARGET_HAS_MIRROR_X: &str = "EDGES::TARGET_HAS_MIRROR_X";
pub const EDGES_TARGET_HAS_MIRROR_Y: &str = "EDGES::TARGET_HAS_MIRROR_Y";
pub const EDGES_TARGET_HAS_MIRROR_Z: &str = "EDGES::TARGET_HAS_MIRROR_Z";
// One of the active edge's quads has an unselected edge opposite it.
pub const EDGES_TARGET_INSIDE_EDGE_RING: &str = "EDGES::TARGET_INSIDE_EDGE_RING";
// Blender's loop select can continue past one of the active edge's ends.
pub const EDGES_TARGET_INSIDE_QUAD_EDGE_LOOP: &str = "EDGES::TARGET_INSIDE_QUAD_EDGE_LOOP";
// A selected edge has two faces that meet at no more than `DISSOLVE_ANGLE_RADIANS`.
pub const EDGES_SELECTION_HAS_DISSOLVABLE: &str = "EDGES::SELECTION_HAS_DISSOLVABLE";
// One or more edges are selected, each has a length, and no two of them share a vertex.
pub const EDGES_SELECTION_IS_SEPARATE: &str = "EDGES::SELECTION_IS_SEPARATE";
// A selected edge is not marked sharp, or is not marked as a seam.
pub const EDGES_SELECTION_LACKS_SHARP_OR_SEAM: &str = "EDGES::SELECTION_LACKS_SHARP_OR_SEAM";

pub const FACES_SELECTION_HAS_CONNECTED_FACES: &str = "FACES::SELECTION_HAS_CONNECTED_FACES";
// The active face's island is not the whole mesh.
pub const FACES_SELECTION_HAS_FACE_ISLANDS: &str = "FACES::SELECTION_HAS_FACE_ISLANDS";
// Each connected group of selected faces has at least two faces.
pub const FACES_SELECTION_IS_PATCHES: &str = "FACES::SELECTION_IS_PATCHES";
pub const FACES_SELECTION_HAS_TRIANGLES: &str = "FACES::SELECTION_HAS_TRIANGLES";
pub const FACES_SELECTION_HAS_QUADS: &str = "FACES::SELECTION_HAS_QUADS";
pub const FACES_SELECTION_HAS_NGONS: &str = "FACES::SELECTION_HAS_NGONS";
pub const FACES_SELECTION_IS_TRIANGLES: &str = "FACES::SELECTION_IS_TRIANGLES";
pub const FACES_SELECTION_IS_QUADS: &str = "FACES::SELECTION_IS_QUADS";
pub const FACES_SELECTION_IS_NGONS: &str = "FACES::SELECTION_IS_NGONS";
// One or more faces are selected, each is a quad with an area, and no two of them share a vertex.
pub const FACES_SELECTION_IS_SEPARATE_QUADS: &str = "FACES::SELECTION_IS_SEPARATE_QUADS";
pub const FACES_TARGET_IS_TRIANGLE: &str = "FACES::TARGET_IS_TRIANGLE";
pub const FACES_TARGET_IS_QUAD: &str = "FACES::TARGET_IS_QUAD";
pub const FACES_TARGET_IS_NGON: &str = "FACES::TARGET_IS_NGON";
// A face has the active face's vertices mirrored on that axis.
pub const FACES_TARGET_HAS_MIRROR_X: &str = "FACES::TARGET_HAS_MIRROR_X";
pub const FACES_TARGET_HAS_MIRROR_Y: &str = "FACES::TARGET_HAS_MIRROR_Y";
pub const FACES_TARGET_HAS_MIRROR_Z: &str = "FACES::TARGET_HAS_MIRROR_Z";

pub const CURVES_HAS_SINGLE_POINT: &str = "CURVES::HAS_SINGLE_POINT";
pub const CURVES_HAS_MULTIPLE_POINTS: &str = "CURVES::HAS_MULTIPLE_POINTS";

pub const CURVES_HAS_BEZIER_SPLINE: &str = "CURVES::HAS_BEZIER_SPLINE";
pub const CURVES_HAS_NURBS_SPLINE: &str = "CURVES::HAS_NURBS_SPLINE";
pub const CURVES_HAS_POLY_SPLINE: &str = "CURVES::HAS_POLY_SPLINE";
// A Bezier control point is selected.
pub const CURVES_HAS_CONTROL_POINTS_SELECTED: &str = "CURVES::HAS_CONTROL_POINTS_SELECTED";
// A Bezier handle is selected.
pub const CURVES_HAS_HANDLES_SELECTED: &str = "CURVES::HAS_HANDLES_SELECTED";
// A point that is not a Bezier point is selected.
pub const CURVES_HAS_POINTS_SELECTED: &str = "CURVES::HAS_POINTS_SELECTED";
pub const CURVES_HAS_VARIED_RADII: &str = "CURVES::HAS_VARIED_RADII";
pub const CURVES_HAS_VARIED_WEIGHTS: &str = "CURVES::HAS_VARIED_WEIGHTS";
pub const CURVES_HAS_VARIED_TILTS: &str = "CURVES::HAS_VARIED_TILTS";
// Blender's Select Similar Direction, run with its default threshold, would leave a visible point unselected.
pub const CURVES_HAS_VARIED_DIRECTIONS: &str = "CURVES::HAS_VARIED_DIRECTIONS";
// Two Bezier points have different handle types.
pub const CURVES_HAS_VARIED_HANDLE_TYPES: &str = "CURVES::HAS_VARIED_HANDLE_TYPES";
pub const CURVES_HAS_VARIED_SPLINE_TYPES: &str = "CURVES::HAS_VARIED_SPLINE_TYPES";

pub const BONES_HAS_SINGLE_BONE: &str = "BONES::HAS_SINGLE_BONE";
pub const BONES_HAS_MULTIPLE_BONES: &str = "BONES::HAS_MULTIPLE_BONES";

// A selected bone has a mirror counterpart in the armature.
pub const BONES_HAS_MIRROR: &str = "BONES::HAS_MIRROR";
// An unselected bone has the same value as a selected bone. For lengths,
// collections, colours and shapes, the values must also vary across the armature.
pub const BONES_SELECTION_HAS_SHARED_LENGTHS: &str = "BONES::SELECTION_HAS_SHARED_LENGTHS";
pub const BONES_SELECTION_HAS_SHARED_PREFIXES: &str = "BONES::SELECTION_HAS_SHARED_PREFIXES";
pub const BONES_SELECTION_HAS_SHARED_SUFFIXES: &str = "BONES::SELECTION_HAS_SHARED_SUFFIXES";
pub const BONES_SELECTION_HAS_SHARED_BONE_COLLECTIONS: &str = "BONES::SELECTION_HAS_SHARED_BONE_COLLECTIONS";
pub const BONES_SELECTION_HAS_SHARED_COLORS: &str = "BONES::SELECTION_HAS_SHARED_COLORS";
pub const BONES_SELECTION_HAS_SHARED_SHAPES: &str = "BONES::SELECTION_HAS_SHARED_SHAPES";
pub const HIERARCHY_SELECTION_HAS_PARENT: &str = "HIERARCHY::SELECTION_HAS_PARENT";
pub const HIERARCHY_SELECTION_HAS_CHILDREN: &str = "HIERARCHY::SELECTION_HAS_CHILDREN";
pub const HIERARCHY_SELECTION_HAS_SIBLINGS: &str = "HIERARCHY::SELECTION_HAS_SIBLINGS";
pub const BONES_POSE_TARGET_HAS_ROTATION: &str = "BONES::POSE_TARGET_HAS_ROTATION";
pub const BONES_POSE_TARGET_HAS_SCALE: &str = "BONES::POSE_TARGET_HAS_SCALE";

pub const LATTICE_HAS_MULTIPLE_POINTS: &str = "LATTICE::HAS_MULTIPLE_POINTS";
// The lattice has more than one point along that axis.
pub const LATTICE_HAS_DEPTH_U: &str = "LATTICE::HAS_DEPTH_U";
pub const LATTICE_HAS_DEPTH_V: &str = "LATTICE::HAS_DEPTH_V";
pub const LATTICE_HAS_DEPTH_W: &str = "LATTICE::HAS_DEPTH_W";

// With sync selection, these follow the mesh select mode. From Blender 5.0, island selection overrides both.
pub const UV_IS_VERTEX_MODE: &str = "UV::IS_VERTEX_MODE";
pub const UV_IS_EDGE_MODE: &str = "UV::IS_EDGE_MODE";
pub const UV_IS_FACE_MODE: &str = "UV::IS_FACE_MODE";
pub const UV_IS_ISLAND_MODE: &str = "UV::IS_ISLAND_MODE";

// More than one UV island is shown in the UV Editor.
pub const UV_HAS_MULTIPLE_ISLANDS: &str = "UV::HAS_MULTIPLE_ISLANDS";
// An island has some, but not all, of its elements of the current select mode selected. It is not given in island mode.
pub const UV_SELECTION_HAS_PARTIAL_ISLANDS: &str = "UV::SELECTION_HAS_PARTIAL_ISLANDS";
// Exactly two elements are selected, in the same island and not next to
// each other, as a shortest path needs. It is not given in island mode.
pub const UV_SELECTION_IS_ISOLATED_PAIR: &str = "UV::SELECTION_IS_ISOLATED_PAIR";
// Sync selection is off, one face has every UV vertex selected, and
// another has only some, so a split would change the selection.
pub const UV_SELECTION_IS_SPLITTABLE: &str = "UV::SELECTION_IS_SPLITTABLE";

// Each of these is given if a selected element has the same measure as an unselected one,
// so Select Similar would add to the selection. In edge mode, this is the UV length.
pub const UV_SELECTION_HAS_SIMILAR_LENGTH: &str = "UV::SELECTION_HAS_SIMILAR_LENGTH";
// In edge mode, the 3D length.
pub const UV_SELECTION_HAS_SIMILAR_LENGTH_3D: &str = "UV::SELECTION_HAS_SIMILAR_LENGTH_3D";
// In face mode, the UV area, and in island mode, the island's UV area.
pub const UV_SELECTION_HAS_SIMILAR_AREA: &str = "UV::SELECTION_HAS_SIMILAR_AREA";
// In face mode, the 3D area, and in island mode, the island's 3D area.
pub const UV_SELECTION_HAS_SIMILAR_AREA_3D: &str = "UV::SELECTION_HAS_SIMILAR_AREA_3D";
// In island mode, the number of faces.
pub const UV_SELECTION_HAS_SIMILAR_ISLAND_FACE_COUNT: &str = "UV::SELECTION_HAS_SIMILAR_ISLAND_FACE_COUNT";

// A pinned UV vertex is not selected.
pub const UV_HAS_UNSELECTED_PINS: &str = "UV::HAS_UNSELECTED_PINS";
// In vertex mode, a selected UV vertex is pinned. In edge mode, a selected UV edge has both ends pinned.
pub const UV_SELECTION_HAS_PINNED: &str = "UV::SELECTION_HAS_PINNED";
// A face is wound clockwise in UV space.
pub const UV_HAS_FLIPPED_FACES: &str = "UV::HAS_FLIPPED_FACES";
// The faces' UV centres are in more than one UDIM tile.
pub const UV_HAS_MULTIPLE_TILES: &str = "UV::HAS_MULTIPLE_TILES";
// Two faces overlap in UV space, in the same island or not. Faces
// that only touch along an edge or at a vertex do not count.
pub const UV_HAS_OVERLAPPING_FACES: &str = "UV::HAS_OVERLAPPING_FACES";

// Every selected mesh has edges and no faces, and no vertex joins more than two edges.
pub const SHAPE_EDGE_CHAINS: &str = "SHAPE::EDGE_CHAINS";
// Every selected mesh is edge chains, and each mesh's vertices are on one plane.
pub const SHAPE_PLANAR_EDGE_CHAINS: &str = "SHAPE::PLANAR_EDGE_CHAINS";
// Every selected mesh has faces, every edge borders one or two faces, and each mesh's vertices are on one plane.
pub const SHAPE_PLANAR_SURFACE: &str = "SHAPE::PLANAR_SURFACE";
// Every selected mesh has faces and every edge borders one or two faces, and no mesh's vertices are on one plane.
pub const SHAPE_NON_PLANAR_SURFACE: &str = "SHAPE::NON_PLANAR_SURFACE";
// Every selected mesh has faces and every edge borders one or two
// faces, and each mesh has an edge that borders only one face.
pub const SHAPE_OPEN_SURFACE: &str = "SHAPE::OPEN_SURFACE";
// A selected mesh has two vertices closer than 0.1 mm.
pub const SHAPE_HAS_OVERLAPPING_VERTICES: &str = "SHAPE::HAS_OVERLAPPING_VERTICES";
// Every selected mesh is one four-cornered face, whose sides meet at right angles.
pub const SHAPE_RECTANGLE: &str = "SHAPE::RECTANGLE";

// Two or more meshes are selected, and every selected mesh but the active one meets
// the active mesh: their surfaces cross or touch, or one is inside the other.
pub const INTERSECTION_WITH_ACTIVE: &str = "INTERSECTION::WITH_ACTIVE";
