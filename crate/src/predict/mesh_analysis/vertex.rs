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

use super::common::{PositionKey, find_mirror_vertex};
use super::general::has_dissolvable_selected_vertex;
use crate::predict::tokens::*;
use rayon::prelude::*;
use std::collections::HashMap;

#[allow(clippy::too_many_arguments)]
pub(super) fn collect_vertex_mode_tokens(
    vertex_positions: &[f32],
    vertex_selection: &[u8],
    edge_vertices: &[i32],
    edges_per_vertex: &[Vec<i32>],
    faces_per_edge: &[Vec<i32>],
    selected_vert_count: i32,
    vert_count: i32,
    active_vert_index: i32,
    active_vert_in_vertex_group: i32,
    vertex_position_map: &HashMap<PositionKey, i32>,
) -> Vec<String> {
    let mut tokens: Vec<String> = Vec::new();

    if edges_per_vertex[..vert_count as usize]
        .iter()
        .any(|edges| edges.is_empty())
    {
        tokens.push(MESH_HAS_LOOSE_VERTICES.into());
    }

    // The selected vertices are isolated if no edge joins two of them.
    // Two such vertices are a pair, and three or more are a group.
    if selected_vert_count >= 2 {
        let mut any_inter_selection_edge = false;
        'scan: for vert in 0..vert_count as usize {
            if vertex_selection[vert] == 0 {
                continue;
            }
            for &edge in &edges_per_vertex[vert] {
                let start = edge_vertices[edge as usize * 2];
                let end = edge_vertices[edge as usize * 2 + 1];
                let other = if start == vert as i32 { end } else { start };
                if other >= 0 && vertex_selection[other as usize] != 0 {
                    any_inter_selection_edge = true;
                    break 'scan;
                }
            }
        }
        if !any_inter_selection_edge {
            if selected_vert_count == 2 {
                tokens.push(SELECTION_ISOLATED_VERTEX_PAIR.into());
            } else {
                tokens.push(SELECTION_ISOLATED_VERTEX_GROUP.into());
            }
        }
    }

    if selected_vert_count > 1 {
        let found_connected = (0..edge_vertices.len() / 2).into_par_iter().any(|edge| {
            let vert0 = edge_vertices[edge * 2];
            let vert1 = edge_vertices[edge * 2 + 1];
            vert0 >= 0 && vert1 >= 0 && vertex_selection[vert0 as usize] != 0 && vertex_selection[vert1 as usize] != 0
        });
        if found_connected {
            tokens.push(VERTICES_SELECTION_HAS_CONNECTED_VERTICES.into());
        }
    }

    if active_vert_index >= 0 {
        let active_vert = active_vert_index as usize;
        // The active vertex is isolated if it is the only selected vertex, or if no vertex next to it is selected.
        if selected_vert_count == 1 && vertex_selection[active_vert] != 0 {
            tokens.push(SELECTION_ISOLATED_TARGET.into());
        } else if selected_vert_count > 1 {
            let mut connected_to_selection = false;
            for &edge_index in &edges_per_vertex[active_vert] {
                let other = if edge_vertices[edge_index as usize * 2] == active_vert_index {
                    edge_vertices[edge_index as usize * 2 + 1]
                } else {
                    edge_vertices[edge_index as usize * 2]
                };
                if other != active_vert_index && vertex_selection[other as usize] != 0 {
                    connected_to_selection = true;
                    break;
                }
            }
            if !connected_to_selection {
                tokens.push(SELECTION_ISOLATED_TARGET.into());
            }
        }

        if active_vert_in_vertex_group != 0 {
            tokens.push(VERTICES_TARGET_IN_VERTEX_GROUP.into());
        }

        let active_edges = &edges_per_vertex[active_vert];
        let is_standalone = active_edges.is_empty();
        let has_wire_edges = !is_standalone
            && active_edges
                .iter()
                .any(|&edge| faces_per_edge[edge as usize].is_empty());

        if is_standalone {
            tokens.push(VERTICES_TARGET_IS_STANDALONE_VERTEX.into());
        }
        if has_wire_edges {
            tokens.push(VERTICES_TARGET_HAS_WIRE_EDGES.into());
        }
        if is_standalone || has_wire_edges {
            tokens.push(VERTICES_TARGET_IS_NAKED_VERTEX.into());
        } else {
            tokens.push(VERTICES_TARGET_IS_MANIFOLD_VERTEX.into());
        }

        let active_x = vertex_positions[active_vert * 3];
        let active_y = vertex_positions[active_vert * 3 + 1];
        let active_z = vertex_positions[active_vert * 3 + 2];
        if find_mirror_vertex(-active_x, active_y, active_z, active_vert_index, vertex_position_map) >= 0 {
            tokens.push(VERTICES_TARGET_HAS_MIRROR_X.into());
        }
        if find_mirror_vertex(active_x, -active_y, active_z, active_vert_index, vertex_position_map) >= 0 {
            tokens.push(VERTICES_TARGET_HAS_MIRROR_Y.into());
        }
        if find_mirror_vertex(active_x, active_y, -active_z, active_vert_index, vertex_position_map) >= 0 {
            tokens.push(VERTICES_TARGET_HAS_MIRROR_Z.into());
        }
    }

    if selected_vert_count > 0
        && has_dissolvable_selected_vertex(
            vertex_selection,
            vertex_positions,
            edge_vertices,
            edges_per_vertex,
            vert_count,
        )
    {
        tokens.push(VERTICES_SELECTION_HAS_DISSOLVABLE.into());
    }

    tokens
}
