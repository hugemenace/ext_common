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

use std::collections::HashMap;

// Positions are compared to within one over this, which is 0.01 mm.
pub(super) const POSITION_SNAP_FACTOR: f32 = 100000.0;

// An edge whose faces meet at this angle or more looks sharp without being marked sharp.
pub(super) const DIHEDRAL_MIN_RADIANS: f32 = 30.0_f32.to_radians();

// An edge or vertex can be dissolved if its faces or edges meet at no more than this angle.
pub(super) const DISSOLVE_ANGLE_RADIANS: f32 = 5.0_f32.to_radians();

// A normal or edge shorter than this has no direction.
pub(super) const MIN_DIRECTION_LENGTH: f32 = 0.0001;

// More than one mesh select mode can be on at once, so the predictor passes the modes as these bit flags.
pub(super) const MODE_VERTEX: i32 = 1;
pub(super) const MODE_EDGE: i32 = 2;
pub(super) const MODE_FACE: i32 = 4;

pub(super) type PositionKey = (i32, i32, i32);

#[derive(Clone, Copy)]
pub(super) struct MeshConnectivity<'a> {
    pub edge_vertices: &'a [i32],
    pub edges_per_vertex: &'a [Vec<i32>],
    pub faces_per_edge: &'a [Vec<i32>],
    pub loop_offsets: &'a [i32],
    pub loop_edges: &'a [i32],
    pub edge_count: i32,
    pub face_count: i32,
}

// Floats cannot be hashed, so a position is looked up as whole multiples of `1 / POSITION_SNAP_FACTOR`.
pub(super) fn position_to_grid_key(x: f32, y: f32, z: f32) -> PositionKey {
    (
        (x * POSITION_SNAP_FACTOR).round() as i32,
        (y * POSITION_SNAP_FACTOR).round() as i32,
        (z * POSITION_SNAP_FACTOR).round() as i32,
    )
}

pub(super) fn dot_product_3d(a: &[f32], b: &[f32]) -> f32 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

pub(super) fn squared_length_3d(vector: &[f32]) -> f32 {
    vector[0] * vector[0] + vector[1] * vector[1] + vector[2] * vector[2]
}

// The lower vertex index is always in the high bits, so that an edge has the same key whichever way round it is given.
pub(super) fn encode_edge_key(a: i32, b: i32) -> u64 {
    let (lower_vert, upper_vert) = if a < b { (a, b) } else { (b, a) };
    ((lower_vert as u32 as u64) << u32::BITS) | (upper_vert as u32 as u64)
}

// `exclude_vert` is the vertex being mirrored, so that a vertex on the mirror plane
// is not its own mirror. The result is -1 if no other vertex is at the position.
pub(super) fn find_mirror_vertex(
    x: f32,
    y: f32,
    z: f32,
    exclude_vert: i32,
    vertex_position_map: &HashMap<PositionKey, i32>,
) -> i32 {
    match vertex_position_map.get(&position_to_grid_key(x, y, z)) {
        Some(&vert_index) if vert_index != exclude_vert => vert_index,
        _ => -1,
    }
}

// The result is -1 if no edge joins the two vertices.
pub(super) fn find_edge_between_verts(vert_a: i32, vert_b: i32, edge_lookup: &HashMap<u64, i32>) -> i32 {
    match edge_lookup.get(&encode_edge_key(vert_a, vert_b)) {
        Some(&edge_index) => edge_index,
        None => -1,
    }
}
