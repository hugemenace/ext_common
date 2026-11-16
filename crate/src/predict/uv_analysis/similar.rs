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

use super::common::{
    MODE_EDGE, MODE_FACE, MODE_ISLAND, UvTopology, face_area_3d, has_similar_value, position_at, signed_uv_area, uv_at,
};
use crate::predict::tokens::*;

// Each token is only given if a selected element matches an unselected one.
#[allow(clippy::too_many_arguments)]
pub(super) fn collect_similar_tokens(
    topology: &UvTopology,
    mode: u8,
    loop_uvs: &[f32],
    loop_positions: &[f32],
    face_loop_offsets: &[i32],
    uv_edge_selected: &[bool],
    face_selected: &[bool],
    island_selected: &[bool],
) -> Vec<String> {
    let mut tokens: Vec<String> = Vec::new();

    if mode == MODE_EDGE {
        let (lengths, lengths_3d) = uv_edge_lengths(topology, loop_uvs, loop_positions);
        if has_similar_value(&lengths, uv_edge_selected) {
            tokens.push(UV_SELECTION_HAS_SIMILAR_LENGTH.into());
        }
        if has_similar_value(&lengths_3d, uv_edge_selected) {
            tokens.push(UV_SELECTION_HAS_SIMILAR_LENGTH_3D.into());
        }
    }

    if mode != MODE_FACE && mode != MODE_ISLAND {
        return tokens;
    }

    let face_count = topology.face_count();
    let mut areas = Vec::with_capacity(face_count);
    let mut areas_3d = Vec::with_capacity(face_count);
    for face_index in 0..face_count {
        let start = face_loop_offsets[face_index] as usize;
        let end = face_loop_offsets[face_index + 1] as usize;
        areas.push(signed_uv_area(loop_uvs, start, end).abs());
        areas_3d.push(face_area_3d(loop_positions, start, end));
    }

    let (areas, areas_3d, selected) = if mode == MODE_ISLAND {
        let mut island_areas = vec![0.0; topology.island_count];
        let mut island_areas_3d = vec![0.0; topology.island_count];
        let mut island_face_counts = vec![0.0; topology.island_count];
        for (face_index, &island) in topology.face_island.iter().enumerate() {
            island_areas[island] += areas[face_index];
            island_areas_3d[island] += areas_3d[face_index];
            island_face_counts[island] += 1.0;
        }

        if has_similar_value(&island_face_counts, island_selected) {
            tokens.push(UV_SELECTION_HAS_SIMILAR_ISLAND_FACE_COUNT.into());
        }

        (island_areas, island_areas_3d, island_selected)
    } else {
        (areas, areas_3d, face_selected)
    };

    if has_similar_value(&areas, selected) {
        tokens.push(UV_SELECTION_HAS_SIMILAR_AREA.into());
    }
    if has_similar_value(&areas_3d, selected) {
        tokens.push(UV_SELECTION_HAS_SIMILAR_AREA_3D.into());
    }

    tokens
}

// Each UV edge is measured along its first loop.
fn uv_edge_lengths(topology: &UvTopology, loop_uvs: &[f32], loop_positions: &[f32]) -> (Vec<f64>, Vec<f64>) {
    let mut lengths = vec![0.0; topology.uv_edge_count];
    let mut lengths_3d = vec![0.0; topology.uv_edge_count];
    let mut measured = vec![false; topology.uv_edge_count];

    for (loop_index, &uv_edge) in topology.loop_uv_edge.iter().enumerate() {
        if measured[uv_edge] {
            continue;
        }
        measured[uv_edge] = true;

        let next_index = topology.loop_next[loop_index];
        let (x0, y0) = uv_at(loop_uvs, loop_index);
        let (x1, y1) = uv_at(loop_uvs, next_index);
        lengths[uv_edge] = ((x1 - x0).powi(2) + (y1 - y0).powi(2)).sqrt();

        let a = position_at(loop_positions, loop_index);
        let b = position_at(loop_positions, next_index);
        lengths_3d[uv_edge] = ((b[0] - a[0]).powi(2) + (b[1] - a[1]).powi(2) + (b[2] - a[2]).powi(2)).sqrt();
    }

    (lengths, lengths_3d)
}
