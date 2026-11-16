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

use super::common::{MODE_EDGE, MODE_VERTEX, UvTopology, group_any, signed_uv_area, uv_at};
use super::overlap::has_overlapping_faces;
use crate::predict::tokens::*;

// A face is flipped if its signed UV area is below minus this, so a face with no area is not flipped.
const FLIPPED_AREA_EPSILON: f64 = 1e-12;

pub(super) fn collect_trait_tokens(
    topology: &UvTopology,
    mode: u8,
    loop_uvs: &[f32],
    loop_pins: &[u8],
    face_loop_offsets: &[i32],
    uv_vertex_selected: &[bool],
    uv_edge_selected: &[bool],
) -> Vec<String> {
    let mut tokens: Vec<String> = Vec::new();

    tokens.extend(collect_pin_tokens(
        topology,
        mode,
        loop_pins,
        uv_vertex_selected,
        uv_edge_selected,
    ));

    let face_count = topology.face_count();
    let face_range = |face_index: usize| {
        (
            face_loop_offsets[face_index] as usize,
            face_loop_offsets[face_index + 1] as usize,
        )
    };

    let has_flipped = (0..face_count).any(|face_index| {
        let (start, end) = face_range(face_index);
        signed_uv_area(loop_uvs, start, end) < -FLIPPED_AREA_EPSILON
    });
    if has_flipped {
        tokens.push(UV_HAS_FLIPPED_FACES.into());
    }

    let face_tile = |face_index: usize| -> (i64, i64) {
        let (start, end) = face_range(face_index);
        let (mut sum_u, mut sum_v) = (0.0, 0.0);
        for loop_index in start..end {
            let (u, v) = uv_at(loop_uvs, loop_index);
            sum_u += u;
            sum_v += v;
        }
        let count = (end - start) as f64;
        ((sum_u / count).floor() as i64, (sum_v / count).floor() as i64)
    };
    if face_count > 1 {
        let first_tile = face_tile(0);
        if (1..face_count).any(|face_index| face_tile(face_index) != first_tile) {
            tokens.push(UV_HAS_MULTIPLE_TILES.into());
        }
    }

    if has_overlapping_faces(loop_uvs, face_loop_offsets) {
        tokens.push(UV_HAS_OVERLAPPING_FACES.into());
    }

    tokens
}

fn collect_pin_tokens(
    topology: &UvTopology,
    mode: u8,
    loop_pins: &[u8],
    uv_vertex_selected: &[bool],
    uv_edge_selected: &[bool],
) -> Vec<String> {
    let mut tokens: Vec<String> = Vec::new();

    let uv_vertex_pinned = group_any(&topology.loop_uv_vertex, topology.uv_vertex_count, loop_pins);

    let has_unselected_pins = uv_vertex_pinned
        .iter()
        .zip(uv_vertex_selected)
        .any(|(&pinned, &selected)| pinned && !selected);
    if has_unselected_pins {
        tokens.push(UV_HAS_UNSELECTED_PINS.into());
    }

    let selection_has_pinned = match mode {
        MODE_VERTEX => uv_vertex_pinned
            .iter()
            .zip(uv_vertex_selected)
            .any(|(&pinned, &selected)| pinned && selected),
        MODE_EDGE => topology.loop_uv_edge.iter().enumerate().any(|(loop_index, &uv_edge)| {
            let (start, end) = topology.loop_edge_vertices(loop_index);
            uv_edge_selected[uv_edge] && uv_vertex_pinned[start] && uv_vertex_pinned[end]
        }),
        _ => false,
    };
    if selection_has_pinned {
        tokens.push(UV_SELECTION_HAS_PINNED.into());
    }

    tokens
}
