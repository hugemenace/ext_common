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
use crate::predict::tokens::*;
use rayon::prelude::*;
use std::collections::{HashMap, HashSet};

#[allow(clippy::too_many_arguments)]
pub(super) fn collect_face_mode_tokens(
    face_selection: &[u8],
    loop_offsets: &[i32],
    loop_edges: &[i32],
    loop_vertices: &[i32],
    faces_per_edge: &[Vec<i32>],
    vertex_positions: &[f32],
    edges_per_vertex: &[Vec<i32>],
    selected_face_count: i32,
    face_count: i32,
    active_face_index: i32,
    vertex_position_map: &HashMap<PositionKey, i32>,
) -> Vec<String> {
    let mut tokens: Vec<String> = Vec::new();

    // A face is loose if each of its edges belongs only to that face,
    // and interior if one of its edges belongs to more than two faces.
    let mut has_loose_face = false;
    let mut has_interior_face = false;
    for face_index in 0..face_count as usize {
        let mut all_edges_are_boundary = true;
        let mut any_interior = false;
        for loop_index in loop_offsets[face_index]..loop_offsets[face_index + 1] {
            let edge_face_count = faces_per_edge[loop_edges[loop_index as usize] as usize].len();
            if edge_face_count != 1 {
                all_edges_are_boundary = false;
            }
            if edge_face_count > 2 {
                any_interior = true;
            }
        }
        if all_edges_are_boundary {
            has_loose_face = true;
        }
        if any_interior {
            has_interior_face = true;
        }
        if has_loose_face && has_interior_face {
            break;
        }
    }
    if has_loose_face {
        tokens.push(MESH_HAS_LOOSE_FACES.into());
    }
    if has_interior_face {
        tokens.push(MESH_HAS_INTERIOR_FACES.into());
    }

    // If there is an active face, only the active face's side count is checked, below.
    if active_face_index < 0 {
        let mut has_triangle = false;
        let mut has_quad = false;
        let mut has_ngon = false;
        for face_index in 0..face_count as usize {
            let face_vert_count = loop_offsets[face_index + 1] - loop_offsets[face_index];
            if face_vert_count == 3 {
                has_triangle = true;
            } else if face_vert_count == 4 {
                has_quad = true;
            } else {
                has_ngon = true;
            }
            if has_triangle && has_quad && has_ngon {
                break;
            }
        }
        if has_triangle {
            tokens.push(MESH_HAS_TRIANGLES.into());
        }
        if has_quad {
            tokens.push(MESH_HAS_QUADS.into());
        }
        if has_ngon {
            tokens.push(MESH_HAS_NGONS.into());
        }
    }

    if selected_face_count > 1 {
        let found_connected = (0..faces_per_edge.len()).into_par_iter().any(|edge_index| {
            faces_per_edge[edge_index]
                .iter()
                .filter(|&&face| face_selection[face as usize] != 0)
                .count()
                >= 2
        });
        if found_connected {
            tokens.push(FACES_SELECTION_HAS_CONNECTED_FACES.into());
        }
    }

    // The selection is patches if each connected group of selected faces has at least two faces.
    if selected_face_count >= 2 {
        let mut patch_visited = vec![false; face_count as usize];
        let mut all_patches_valid = true;
        for seed in 0..face_count as usize {
            if face_selection[seed] == 0 || patch_visited[seed] {
                continue;
            }
            let mut queue = vec![seed as i32];
            patch_visited[seed] = true;
            let mut component_size = 1i32;
            while let Some(current) = queue.pop() {
                for loop_index in loop_offsets[current as usize]..loop_offsets[current as usize + 1] {
                    for &adjacent_face in &faces_per_edge[loop_edges[loop_index as usize] as usize] {
                        let adjacent = adjacent_face as usize;
                        if !patch_visited[adjacent] && face_selection[adjacent] != 0 {
                            patch_visited[adjacent] = true;
                            queue.push(adjacent_face);
                            component_size += 1;
                        }
                    }
                }
            }
            if component_size < 2 {
                all_patches_valid = false;
                break;
            }
        }
        if all_patches_valid {
            tokens.push(FACES_SELECTION_IS_PATCHES.into());
        }
    }

    if selected_face_count > 0 {
        let mut selection_has_triangle = false;
        let mut selection_has_quad = false;
        let mut selection_has_ngon = false;
        let mut selection_all_triangles = true;
        let mut selection_all_quads = true;
        let mut selection_all_ngons = true;
        for face_index in 0..face_count as usize {
            if face_selection[face_index] == 0 {
                continue;
            }
            let face_vert_count = loop_offsets[face_index + 1] - loop_offsets[face_index];
            if face_vert_count == 3 {
                selection_has_triangle = true;
                selection_all_quads = false;
                selection_all_ngons = false;
            } else if face_vert_count == 4 {
                selection_has_quad = true;
                selection_all_triangles = false;
                selection_all_ngons = false;
            } else {
                selection_has_ngon = true;
                selection_all_triangles = false;
                selection_all_quads = false;
            }
            if selection_has_triangle && selection_has_quad && selection_has_ngon {
                break;
            }
        }
        if selection_has_triangle {
            tokens.push(FACES_SELECTION_HAS_TRIANGLES.into());
        }
        if selection_has_quad {
            tokens.push(FACES_SELECTION_HAS_QUADS.into());
        }
        if selection_has_ngon {
            tokens.push(FACES_SELECTION_HAS_NGONS.into());
        }
        if selection_all_triangles {
            tokens.push(FACES_SELECTION_IS_TRIANGLES.into());
        }
        if selection_all_quads {
            tokens.push(FACES_SELECTION_IS_QUADS.into());
        }
        if selection_all_ngons {
            tokens.push(FACES_SELECTION_IS_NGONS.into());
        }
    }

    if active_face_index >= 0 {
        let active_face = active_face_index as usize;
        let active_face_loop_start = loop_offsets[active_face] as usize;
        let active_face_loop_end = loop_offsets[active_face + 1] as usize;
        let active_face_vert_count = (active_face_loop_end - active_face_loop_start) as i32;

        if active_face_vert_count == 3 {
            tokens.push(FACES_TARGET_IS_TRIANGLE.into());
        } else if active_face_vert_count == 4 {
            tokens.push(FACES_TARGET_IS_QUAD.into());
        } else {
            tokens.push(FACES_TARGET_IS_NGON.into());
        }

        // The active face is isolated if it is the only selected face, or if no face next to it is selected.
        if selected_face_count == 1 && face_selection[active_face] != 0 {
            tokens.push(SELECTION_ISOLATED_TARGET.into());
        } else if selected_face_count > 1 {
            let mut is_isolated = true;
            'isolated_scan: for loop_index in active_face_loop_start..active_face_loop_end {
                for &adjacent_face in &faces_per_edge[loop_edges[loop_index] as usize] {
                    if adjacent_face != active_face_index && face_selection[adjacent_face as usize] != 0 {
                        is_isolated = false;
                        break 'isolated_scan;
                    }
                }
            }
            if is_isolated {
                tokens.push(SELECTION_ISOLATED_TARGET.into());
            }
        }

        // If the faces connected to the active face are not all the
        // faces of the mesh, the mesh has more than one island.
        if face_count > 1 {
            let mut island_visited = vec![false; face_count as usize];
            let mut queue = vec![active_face_index];
            island_visited[active_face] = true;
            let mut reached = 1;
            while let Some(current) = queue.pop() {
                for loop_index in loop_offsets[current as usize]..loop_offsets[current as usize + 1] {
                    for &adjacent_face in &faces_per_edge[loop_edges[loop_index as usize] as usize] {
                        if !island_visited[adjacent_face as usize] {
                            island_visited[adjacent_face as usize] = true;
                            queue.push(adjacent_face);
                            reached += 1;
                        }
                    }
                }
            }
            if reached < face_count {
                tokens.push(FACES_SELECTION_HAS_FACE_ISLANDS.into());
            }
        }

        // The active face has a mirror on an axis if a face has the vertices mirrored
        // across that axis. Only the faces at the first mirrored vertex can have them all.
        let mirror_tokens = [
            FACES_TARGET_HAS_MIRROR_X,
            FACES_TARGET_HAS_MIRROR_Y,
            FACES_TARGET_HAS_MIRROR_Z,
        ];
        for (axis, mirror_token) in mirror_tokens.into_iter().enumerate() {
            let mut mirrored_verts: Vec<i32> = Vec::with_capacity(active_face_vert_count as usize);
            let mut all_mirror_verts_found = true;
            for corner_index in 0..active_face_vert_count as usize {
                let vert_index = loop_vertices[active_face_loop_start + corner_index];
                let x = vertex_positions[vert_index as usize * 3];
                let y = vertex_positions[vert_index as usize * 3 + 1];
                let z = vertex_positions[vert_index as usize * 3 + 2];
                let mirrored_x = if axis == 0 { -x } else { x };
                let mirrored_y = if axis == 1 { -y } else { y };
                let mirrored_z = if axis == 2 { -z } else { z };
                let mirrored = find_mirror_vertex(mirrored_x, mirrored_y, mirrored_z, vert_index, vertex_position_map);
                if mirrored < 0 {
                    all_mirror_verts_found = false;
                    break;
                }
                mirrored_verts.push(mirrored);
            }
            if !all_mirror_verts_found {
                continue;
            }

            // The vertices are compared sorted, since a mirrored face is wound the other way round.
            let mut sorted_mirrored_verts = mirrored_verts.clone();
            sorted_mirrored_verts.sort();

            let mut candidate_faces: HashSet<i32> = HashSet::new();
            for &edge_index in &edges_per_vertex[mirrored_verts[0] as usize] {
                for &candidate_face in &faces_per_edge[edge_index as usize] {
                    if candidate_face != active_face_index {
                        candidate_faces.insert(candidate_face);
                    }
                }
            }

            for &candidate_face in &candidate_faces {
                let candidate_loop_start = loop_offsets[candidate_face as usize] as usize;
                let candidate_loop_end = loop_offsets[candidate_face as usize + 1] as usize;
                if (candidate_loop_end - candidate_loop_start) as i32 != active_face_vert_count {
                    continue;
                }
                let mut candidate_verts: Vec<i32> = (0..active_face_vert_count as usize)
                    .map(|corner_index| loop_vertices[candidate_loop_start + corner_index])
                    .collect();
                candidate_verts.sort();
                if candidate_verts == sorted_mirrored_verts {
                    tokens.push(mirror_token.into());
                    break;
                }
            }
        }
    }

    tokens
}
