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

use super::common::squared_length_3d;
use crate::predict::tokens::*;

// A squared length below this is treated as zero, so the element has no length or no area.
const DEGENERATE_EPSILON: f32 = 1e-9;
const QUAD_CORNERS: usize = 4;

fn position(vertex_positions: &[f32], vert: i32) -> [f32; 3] {
    let start = vert as usize * 3;
    [
        vertex_positions[start],
        vertex_positions[start + 1],
        vertex_positions[start + 2],
    ]
}

fn difference(end: [f32; 3], start: [f32; 3]) -> [f32; 3] {
    [end[0] - start[0], end[1] - start[1], end[2] - start[2]]
}

fn is_degenerate(vector: [f32; 3]) -> bool {
    squared_length_3d(&vector) < DEGENERATE_EPSILON
}

fn normalized(vector: [f32; 3]) -> [f32; 3] {
    let length = squared_length_3d(&vector).sqrt();
    [vector[0] / length, vector[1] / length, vector[2] / length]
}

fn cross(a: [f32; 3], b: [f32; 3]) -> [f32; 3] {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}

// Each vertex may be used once, so this returns `false` as soon as a vertex is used a second time.
fn claim(used: &mut [bool], vert: i32) -> bool {
    let slot = &mut used[vert as usize];
    if *slot {
        return false;
    }
    *slot = true;
    true
}

pub(super) fn collect_non_coincident_pair_tokens(vertex_positions: &[f32], vertex_selection: &[u8]) -> Vec<String> {
    let mut selected = (0..vertex_selection.len()).filter(|&vert| vertex_selection[vert] != 0);
    let (Some(start), Some(end), None) = (selected.next(), selected.next(), selected.next()) else {
        return Vec::new();
    };
    let span = difference(
        position(vertex_positions, end as i32),
        position(vertex_positions, start as i32),
    );
    if is_degenerate(span) {
        return Vec::new();
    }
    vec![VERTICES_SELECTION_IS_NON_COINCIDENT_PAIR.into()]
}

pub(super) fn collect_separate_edge_tokens(
    vertex_positions: &[f32],
    edge_vertices: &[i32],
    edge_selection: &[u8],
) -> Vec<String> {
    let mut used = vec![false; vertex_positions.len() / 3];
    let mut any_selected = false;
    for (edge, _) in edge_selection.iter().enumerate().filter(|&(_, &select)| select != 0) {
        let (start, end) = (edge_vertices[edge * 2], edge_vertices[edge * 2 + 1]);
        if !claim(&mut used, start) || !claim(&mut used, end) {
            return Vec::new();
        }
        if is_degenerate(difference(
            position(vertex_positions, end),
            position(vertex_positions, start),
        )) {
            return Vec::new();
        }
        any_selected = true;
    }
    if !any_selected {
        return Vec::new();
    }
    vec![EDGES_SELECTION_IS_SEPARATE.into()]
}

pub(super) fn collect_unmarked_edge_tokens(edge_selection: &[u8], edge_seam: &[u8], edge_sharp: &[u8]) -> Vec<String> {
    let unmarked = (0..edge_selection.len())
        .any(|edge| edge_selection[edge] != 0 && (edge_seam[edge] == 0 || edge_sharp[edge] == 0));
    if !unmarked {
        return Vec::new();
    }
    vec![EDGES_SELECTION_LACKS_SHARP_OR_SEAM.into()]
}

// Each axis is the average of the two opposite sides that run in its direction. If the axes are parallel, or one has no
// length, the quad has no area. The parallel test uses normalized axes, so a small quad is not treated as degenerate.
fn quad_is_degenerate(corners: [[f32; 3]; QUAD_CORNERS]) -> bool {
    let first = difference(corners[1], corners[0]);
    let second = difference(corners[2], corners[3]);
    let third = difference(corners[3], corners[0]);
    let fourth = difference(corners[2], corners[1]);
    let axis_u = [
        (first[0] + second[0]) / 2.0,
        (first[1] + second[1]) / 2.0,
        (first[2] + second[2]) / 2.0,
    ];
    let axis_v = [
        (third[0] + fourth[0]) / 2.0,
        (third[1] + fourth[1]) / 2.0,
        (third[2] + fourth[2]) / 2.0,
    ];
    if is_degenerate(axis_u) || is_degenerate(axis_v) {
        return true;
    }
    is_degenerate(cross(normalized(axis_u), normalized(axis_v)))
}

pub(super) fn collect_separate_quad_tokens(
    vertex_positions: &[f32],
    face_selection: &[u8],
    loop_offsets: &[i32],
    loop_vertices: &[i32],
) -> Vec<String> {
    let mut used = vec![false; vertex_positions.len() / 3];
    let mut any_selected = false;
    for (face, _) in face_selection.iter().enumerate().filter(|&(_, &select)| select != 0) {
        let loops = loop_offsets[face] as usize..loop_offsets[face + 1] as usize;
        let Ok(verts) = <[i32; QUAD_CORNERS]>::try_from(&loop_vertices[loops]) else {
            return Vec::new();
        };
        if !verts.iter().all(|&vert| claim(&mut used, vert)) {
            return Vec::new();
        }
        if quad_is_degenerate(verts.map(|vert| position(vertex_positions, vert))) {
            return Vec::new();
        }
        any_selected = true;
    }
    if !any_selected {
        return Vec::new();
    }
    vec![FACES_SELECTION_IS_SEPARATE_QUADS.into()]
}
