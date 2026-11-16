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

use super::common::{MODE_EDGE, MODE_ISLAND, MODE_VERTEX, UvTopology};
use crate::predict::tokens::*;
use std::collections::HashSet;

// `element_selected` and `element_island` are for the elements of the current select mode.
pub(super) fn collect_island_tokens(
    topology: &UvTopology,
    mode: u8,
    sync: bool,
    element_selected: &[bool],
    element_island: &[usize],
    loop_vert_selection: &[u8],
) -> Vec<String> {
    let mut tokens: Vec<String> = Vec::new();

    if topology.island_count > 1 {
        tokens.push(UV_HAS_MULTIPLE_ISLANDS.into());
    }

    if mode != MODE_ISLAND {
        if has_partial_islands(element_selected, element_island, topology.island_count) {
            tokens.push(UV_SELECTION_HAS_PARTIAL_ISLANDS.into());
        }

        if is_isolated_pair(topology, mode, element_selected, element_island) {
            tokens.push(UV_SELECTION_IS_ISOLATED_PAIR.into());
        }
    }

    // Blender 4.5 does not split with sync selection, and 5.0 and later do not split with sync
    // selection in Shared Vertex sticky mode, so a split is only predicted without sync selection.
    if !sync && is_splittable(topology, loop_vert_selection) {
        tokens.push(UV_SELECTION_IS_SPLITTABLE.into());
    }

    tokens
}

fn has_partial_islands(element_selected: &[bool], element_island: &[usize], island_count: usize) -> bool {
    let mut totals = vec![0usize; island_count];
    let mut selected = vec![0usize; island_count];

    for (element, &island) in element_island.iter().enumerate() {
        totals[island] += 1;
        if element_selected[element] {
            selected[island] += 1;
        }
    }

    totals
        .iter()
        .zip(&selected)
        .any(|(&total, &count)| count > 0 && count < total)
}

fn is_isolated_pair(topology: &UvTopology, mode: u8, element_selected: &[bool], element_island: &[usize]) -> bool {
    let selected: Vec<usize> = (0..element_selected.len())
        .filter(|&element| element_selected[element])
        .collect();
    if selected.len() != 2 {
        return false;
    }

    let (a, b) = (selected[0], selected[1]);
    if element_island[a] != element_island[b] {
        return false;
    }

    !are_adjacent(topology, mode, a, b)
}

// Vertices are next to each other if a UV edge joins them, and edges or faces are if they share a UV vertex.
fn are_adjacent(topology: &UvTopology, mode: u8, a: usize, b: usize) -> bool {
    let loop_count = topology.loop_uv_vertex.len();

    if mode == MODE_VERTEX {
        return (0..loop_count).any(|loop_index| {
            let (start, end) = topology.loop_edge_vertices(loop_index);
            (start == a && end == b) || (start == b && end == a)
        });
    }

    let element_vertices = |element: usize| -> HashSet<usize> {
        let mut vertices = HashSet::new();
        for loop_index in 0..loop_count {
            if mode == MODE_EDGE && topology.loop_uv_edge[loop_index] == element {
                let (start, end) = topology.loop_edge_vertices(loop_index);
                vertices.insert(start);
                vertices.insert(end);
            } else if mode != MODE_EDGE && topology.loop_face[loop_index] == element {
                vertices.insert(topology.loop_uv_vertex[loop_index]);
            }
        }
        vertices
    };

    !element_vertices(a).is_disjoint(&element_vertices(b))
}

// Split keeps only the faces whose UV vertices are all selected. So it only changes
// the selection if one face is fully selected and another is partly selected.
fn is_splittable(topology: &UvTopology, loop_vert_selection: &[u8]) -> bool {
    let face_count = topology.face_count();
    let mut loop_totals = vec![0usize; face_count];
    let mut loop_selected = vec![0usize; face_count];

    for (loop_index, &face_index) in topology.loop_face.iter().enumerate() {
        loop_totals[face_index] += 1;
        if loop_vert_selection[loop_index] != 0 {
            loop_selected[face_index] += 1;
        }
    }

    let mut has_full_face = false;
    let mut has_partial_face = false;
    for (&total, &selected) in loop_totals.iter().zip(&loop_selected) {
        has_full_face |= selected == total;
        has_partial_face |= selected > 0 && selected < total;
    }

    has_full_face && has_partial_face
}
