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
    DIHEDRAL_MIN_RADIANS, MIN_DIRECTION_LENGTH, MODE_EDGE, MODE_FACE, MeshConnectivity, PositionKey, dot_product_3d,
    find_edge_between_verts, find_mirror_vertex, squared_length_3d,
};
use super::general::has_dissolvable_selected_edge;
use crate::predict::tokens::*;
use crate::quad_loop::quad_loop_step;
use std::collections::{HashMap, HashSet};

// Edge lengths are multiplied by this and rounded, so lengths that differ only in later digits compare as equal.
const LENGTH_KEY_SCALE: f32 = 10_000.0;
// A side of a vertex loop shorter than this has no angle.
const MIN_LOOP_SIDE_LENGTH: f32 = 1e-10;
// Cross products within this of zero do not decide whether a vertex loop is convex.
const CONVEXITY_TOLERANCE: f32 = 1e-10;

#[allow(clippy::too_many_arguments)]
pub(super) fn collect_edge_mode_tokens(
    edge_vertices: &[i32],
    edge_selection: &[u8],
    edge_seam: &[u8],
    edge_sharp: &[u8],
    edge_crease: &[f32],
    edge_bevel: &[f32],
    vertex_positions: &[f32],
    edges_per_vertex: &[Vec<i32>],
    faces_per_edge: &[Vec<i32>],
    loop_offsets: &[i32],
    loop_edges: &[i32],
    face_normals: &[f32],
    selected_edge_count: i32,
    edge_count: i32,
    active_edge_index: i32,
    vertex_position_map: &HashMap<PositionKey, i32>,
    edge_lookup: &HashMap<u64, i32>,
) -> Vec<String> {
    let mut tokens: Vec<String> = Vec::new();

    let edge_faces = &faces_per_edge[..edge_count as usize];
    if edge_faces.iter().any(|faces| faces.is_empty()) {
        tokens.push(MESH_HAS_LOOSE_EDGES.into());
    }

    // If there is an active edge, only the active edge is checked for being naked, below.
    if active_edge_index < 0 && edge_faces.iter().any(|faces| faces.len() == 1) {
        tokens.push(MESH_HAS_NAKED_EDGES.into());
    }

    if selected_edge_count > 0 {
        let vertex_degree_in_selection = vertex_degrees_in_selection(edge_selection, edge_vertices, edge_count);

        if selected_edge_count > 1 {
            for &degree in vertex_degree_in_selection.values() {
                if degree >= 2 {
                    tokens.push(EDGES_SELECTION_HAS_CONNECTED_EDGES.into());
                    break;
                }
            }
        }

        if selected_edge_count > 1 {
            let compute_edge_length = |edge_index: usize| -> f32 {
                let vert0 = edge_vertices[edge_index * 2];
                let vert1 = edge_vertices[edge_index * 2 + 1];
                if vert0 < 0 || vert1 < 0 {
                    return 0.0;
                }
                let vert0 = vert0 as usize;
                let vert1 = vert1 as usize;
                let delta_x = vertex_positions[vert0 * 3] - vertex_positions[vert1 * 3];
                let delta_y = vertex_positions[vert0 * 3 + 1] - vertex_positions[vert1 * 3 + 1];
                let delta_z = vertex_positions[vert0 * 3 + 2] - vertex_positions[vert1 * 3 + 2];

                (delta_x * delta_x + delta_y * delta_y + delta_z * delta_z).sqrt()
            };
            let length_key = |length: f32| (length * LENGTH_KEY_SCALE).round() as i32;
            let reference_key = (0..edge_count as usize)
                .find(|&edge_index| edge_selection[edge_index] != 0)
                .map(|edge_index| length_key(compute_edge_length(edge_index)))
                .unwrap_or(0);
            let varied = (0..edge_count as usize)
                .filter(|&edge_index| edge_selection[edge_index] != 0)
                .any(|edge_index| length_key(compute_edge_length(edge_index)) != reference_key);
            if varied {
                tokens.push(EDGES_SELECTION_HAS_VARIED_LENGTHS.into());
            } else {
                tokens.push(EDGES_SELECTION_HAS_UNIFORM_LENGTHS.into());
            }
        }

        {
            let components = selected_edge_components(edge_selection, edge_vertices, edges_per_vertex, edge_count);
            let total_components = components.len();
            let mut loop_components = 0;
            let mut chain_components = 0;
            let mut quad_loop_components = 0;
            // Whether each loop or chain component is a loop, and its number of edges.
            let mut valid_components: Vec<(bool, usize)> = Vec::new();
            for component_edges in &components {
                match component_shape(component_edges, edge_vertices, &vertex_degree_in_selection) {
                    ComponentShape::Loop => {
                        loop_components += 1;
                        valid_components.push((true, component_edges.len()));
                    }
                    ComponentShape::Chain { .. } => {
                        chain_components += 1;
                        valid_components.push((false, component_edges.len()));
                    }
                    ComponentShape::Other => {}
                }

                if is_complete_quad_loop(component_edges, edge_vertices, edges_per_vertex, faces_per_edge) {
                    quad_loop_components += 1;
                }
            }

            if loop_components > 0 {
                tokens.push(EDGES_SELECTION_HAS_EDGE_LOOPS.into());
            }
            if loop_components == 1 && total_components == 1 {
                tokens.push(EDGES_SELECTION_IS_EDGE_LOOP.into());
            }
            if loop_components == total_components && loop_components > 0 {
                tokens.push(EDGES_SELECTION_IS_EDGE_LOOPS.into());
            }
            if quad_loop_components == total_components && quad_loop_components > 0 {
                tokens.push(EDGES_SELECTION_IS_QUAD_EDGE_LOOPS.into());
            }
            if chain_components > 0 {
                tokens.push(EDGES_SELECTION_HAS_EDGE_CHAINS.into());
            }
            if chain_components == 1 && total_components == 1 {
                tokens.push(EDGES_SELECTION_IS_EDGE_CHAIN.into());
            }
            if chain_components == total_components && chain_components > 0 {
                tokens.push(EDGES_SELECTION_IS_EDGE_CHAINS.into());
            }

            // Bridging needs exactly two components that are both loops or both chains.
            if valid_components.len() == 2 && total_components == 2 && valid_components[0].0 == valid_components[1].0 {
                tokens.push(EDGES_SELECTION_HAS_BRIDGE_ENDS.into());
            }
        }

        if has_dissolvable_selected_edge(edge_selection, faces_per_edge, face_normals, edge_count) {
            tokens.push(EDGES_SELECTION_HAS_DISSOLVABLE.into());
        }
    }

    if active_edge_index >= 0 {
        let active_edge = active_edge_index as usize;
        let active_edge_vert0 = edge_vertices[active_edge * 2];
        let active_edge_vert1 = edge_vertices[active_edge * 2 + 1];

        if edge_seam[active_edge] != 0 {
            tokens.push(EDGES_TARGET_HAS_SEAM.into());
        }
        if edge_sharp[active_edge] != 0 {
            tokens.push(EDGES_TARGET_HAS_SHARP.into());
        }
        if edge_crease[active_edge] > 0.0 {
            tokens.push(EDGES_TARGET_HAS_CREASE.into());
        }
        if edge_bevel[active_edge] > 0.0 {
            tokens.push(EDGES_TARGET_HAS_BEVEL.into());
        }

        let active_edge_linked_faces = &faces_per_edge[active_edge];
        if active_edge_linked_faces.is_empty() {
            tokens.push(EDGES_TARGET_IS_FACELESS_EDGE.into());
        } else if active_edge_linked_faces.len() == 1 {
            tokens.push(EDGES_TARGET_IS_NAKED_EDGE.into());
            tokens.push(EDGES_TARGET_IS_BOUNDARY_EDGE.into());
        } else if active_edge_linked_faces.len() == 2 {
            tokens.push(EDGES_TARGET_IS_MANIFOLD_EDGE.into());
            tokens.push(EDGES_TARGET_IS_SHARED_EDGE.into());

            // If the two faces meet at `DIHEDRAL_MIN_RADIANS` or more, the edge looks sharp without being marked sharp.
            let face_index_0 = active_edge_linked_faces[0] as usize;
            let face_index_1 = active_edge_linked_faces[1] as usize;
            let face_normal_0 = &face_normals[face_index_0 * 3..face_index_0 * 3 + 3];
            let face_normal_1 = &face_normals[face_index_1 * 3..face_index_1 * 3 + 3];
            let normal_length_0 = squared_length_3d(face_normal_0).sqrt();
            let normal_length_1 = squared_length_3d(face_normal_1).sqrt();
            if normal_length_0 > MIN_DIRECTION_LENGTH && normal_length_1 > MIN_DIRECTION_LENGTH {
                let cosine = dot_product_3d(face_normal_0, face_normal_1) / (normal_length_0 * normal_length_1);
                // Rounding can take the cosine just outside -1 to 1, where `acos` gives `NaN`.
                let dihedral_angle = cosine.clamp(-1.0, 1.0).acos();
                if dihedral_angle >= DIHEDRAL_MIN_RADIANS {
                    tokens.push(EDGES_TARGET_IS_BOUNDARY_EDGE.into());
                    tokens.push(EDGES_TARGET_IS_FAUX_SHARP_EDGE.into());
                }
            }
        } else {
            tokens.push(EDGES_TARGET_IS_NON_MANIFOLD_EDGE.into());
            tokens.push(EDGES_TARGET_IS_SHARED_EDGE.into());
        }

        // The active edge is isolated if no other selected edge touches it,
        // and dangling if other selected edges touch only one of its ends.
        if selected_edge_count > 0 && active_edge_vert0 >= 0 && active_edge_vert1 >= 0 {
            if selected_edge_count == 1 && edge_selection[active_edge] != 0 {
                tokens.push(SELECTION_ISOLATED_TARGET.into());
            } else {
                let mut vert0_connects_to_selection = false;
                let mut vert1_connects_to_selection = false;
                for &edge_index in &edges_per_vertex[active_edge_vert0 as usize] {
                    if edge_index != active_edge_index && edge_selection[edge_index as usize] != 0 {
                        vert0_connects_to_selection = true;
                        break;
                    }
                }
                for &edge_index in &edges_per_vertex[active_edge_vert1 as usize] {
                    if edge_index != active_edge_index && edge_selection[edge_index as usize] != 0 {
                        vert1_connects_to_selection = true;
                        break;
                    }
                }
                if !vert0_connects_to_selection && !vert1_connects_to_selection {
                    tokens.push(SELECTION_ISOLATED_TARGET.into());
                } else if vert0_connects_to_selection != vert1_connects_to_selection {
                    tokens.push(EDGES_TARGET_IS_DANGLING_EDGE.into());
                }
            }
        }

        if active_edge_vert0 < 0 || active_edge_vert1 < 0 {
            return tokens;
        }
        let vert0_x = vertex_positions[active_edge_vert0 as usize * 3];
        let vert0_y = vertex_positions[active_edge_vert0 as usize * 3 + 1];
        let vert0_z = vertex_positions[active_edge_vert0 as usize * 3 + 2];
        let vert1_x = vertex_positions[active_edge_vert1 as usize * 3];
        let vert1_y = vertex_positions[active_edge_vert1 as usize * 3 + 1];
        let vert1_z = vertex_positions[active_edge_vert1 as usize * 3 + 2];
        // The active edge has a mirror on an axis if an edge joins the vertices mirrored across that axis.
        let mirror_tokens = [
            EDGES_TARGET_HAS_MIRROR_X,
            EDGES_TARGET_HAS_MIRROR_Y,
            EDGES_TARGET_HAS_MIRROR_Z,
        ];
        for (axis, mirror_token) in mirror_tokens.into_iter().enumerate() {
            let mirrored_vert0_x = if axis == 0 { -vert0_x } else { vert0_x };
            let mirrored_vert0_y = if axis == 1 { -vert0_y } else { vert0_y };
            let mirrored_vert0_z = if axis == 2 { -vert0_z } else { vert0_z };
            let mirrored_vert1_x = if axis == 0 { -vert1_x } else { vert1_x };
            let mirrored_vert1_y = if axis == 1 { -vert1_y } else { vert1_y };
            let mirrored_vert1_z = if axis == 2 { -vert1_z } else { vert1_z };
            let mirrored_vert0 = find_mirror_vertex(
                mirrored_vert0_x,
                mirrored_vert0_y,
                mirrored_vert0_z,
                active_edge_vert0,
                vertex_position_map,
            );
            let mirrored_vert1 = find_mirror_vertex(
                mirrored_vert1_x,
                mirrored_vert1_y,
                mirrored_vert1_z,
                active_edge_vert1,
                vertex_position_map,
            );
            if mirrored_vert0 < 0 || mirrored_vert1 < 0 {
                continue;
            }
            let mirrored_edge = find_edge_between_verts(mirrored_vert0, mirrored_vert1, edge_lookup);
            if mirrored_edge >= 0 && mirrored_edge != active_edge_index {
                tokens.push(mirror_token.into());
            }
        }

        // Blender's edge ring steps from an edge to the opposite edge of a quad. So the active edge
        // is in a ring if one of its quads has an unselected edge that shares no vertex with it.
        let mut ring_found = false;
        for &face_index in active_edge_linked_faces {
            if ring_found {
                break;
            }
            let face_loop_start = loop_offsets[face_index as usize] as usize;
            let face_loop_end = loop_offsets[face_index as usize + 1] as usize;
            if face_loop_end - face_loop_start != 4 {
                continue;
            }
            for &loop_edge in &loop_edges[face_loop_start..face_loop_end] {
                if loop_edge == active_edge_index || edge_selection[loop_edge as usize] != 0 {
                    continue;
                }
                let ring_edge_vert0 = edge_vertices[loop_edge as usize * 2];
                let ring_edge_vert1 = edge_vertices[loop_edge as usize * 2 + 1];
                if ring_edge_vert0 != active_edge_vert0
                    && ring_edge_vert0 != active_edge_vert1
                    && ring_edge_vert1 != active_edge_vert0
                    && ring_edge_vert1 != active_edge_vert1
                {
                    tokens.push(EDGES_TARGET_INSIDE_EDGE_RING.into());
                    ring_found = true;
                    break;
                }
            }
        }

        // The active edge is in a quad loop if Blender's loop select can continue past either of its ends.
        if quad_loop_step(active_edge_index, active_edge_vert0, faces_per_edge, edges_per_vertex).is_some()
            || quad_loop_step(active_edge_index, active_edge_vert1, faces_per_edge, edges_per_vertex).is_some()
        {
            tokens.push(EDGES_TARGET_INSIDE_QUAD_EDGE_LOOP.into());
        }
    }

    tokens
}

// A component is one complete quad loop if walking the loop both ways from its first edge stays
// inside the component and reaches every edge of it. A single edge does not count, because then
// every edge between two vertices that are not in a quad grid, such as any edge of a cube, would.
fn is_complete_quad_loop(
    component_edges: &[usize],
    edge_vertices: &[i32],
    edges_per_vertex: &[Vec<i32>],
    faces_per_edge: &[Vec<i32>],
) -> bool {
    if component_edges.len() < 2 {
        return false;
    }
    // A quad loop can only be followed along edges with one or two faces.
    if component_edges
        .iter()
        .any(|&edge| !(1..=2).contains(&faces_per_edge[edge].len()))
    {
        return false;
    }

    let component: HashSet<i32> = component_edges.iter().map(|&edge| edge as i32).collect();
    let start = component_edges[0] as i32;
    let mut visited: HashSet<i32> = HashSet::from([start]);

    for endpoint_side in 0..2 {
        let mut edge = start;
        let mut vert = edge_vertices[start as usize * 2 + endpoint_side];
        let mut closed = false;

        while vert >= 0 {
            let Some(next) = quad_loop_step(edge, vert, faces_per_edge, edges_per_vertex) else {
                break;
            };
            if next == start {
                closed = true;
                break;
            }
            if !component.contains(&next) {
                return false;
            }
            if !visited.insert(next) {
                break;
            }
            let next_vert0 = edge_vertices[next as usize * 2];
            let next_vert1 = edge_vertices[next as usize * 2 + 1];
            vert = if next_vert0 == vert { next_vert1 } else { next_vert0 };
            edge = next;
        }

        if closed {
            break;
        }
    }

    visited.len() == component.len()
}

// The token is given if a selected closed loop has corners that are not all the same angle, so that LoopTools'
// Circle would change it. If the selection holds whole faces, the loop is the boundary of those faces.
pub(super) fn collect_circularizable_tokens(
    edge_selection: &[u8],
    edge_vertices: &[i32],
    edges_per_vertex: &[Vec<i32>],
    vertex_positions: &[f32],
    loop_offsets: &[i32],
    loop_edges: &[i32],
    edge_count: i32,
) -> Vec<String> {
    const ANGLE_TOLERANCE: f32 = 1e-4;

    let enclosed_face_counts = enclosed_faces_per_edge(edge_selection, loop_offsets, loop_edges, edge_count);

    for component_edges in selected_edge_components(edge_selection, edge_vertices, edges_per_vertex, edge_count) {
        let has_enclosed = component_edges.iter().any(|&edge| enclosed_face_counts[edge] > 0);
        let loop_edge_set: Vec<usize> = if has_enclosed {
            component_edges
                .iter()
                .copied()
                .filter(|&edge| enclosed_face_counts[edge] == 1)
                .collect()
        } else {
            component_edges
        };

        if loop_edge_set.is_empty() {
            continue;
        }

        let mut vertex_neighbors: HashMap<i32, Vec<i32>> = HashMap::new();
        let mut degenerate = false;
        for &edge in &loop_edge_set {
            let vert0 = edge_vertices[edge * 2];
            let vert1 = edge_vertices[edge * 2 + 1];
            if vert0 < 0 || vert1 < 0 {
                degenerate = true;
                break;
            }
            vertex_neighbors.entry(vert0).or_default().push(vert1);
            vertex_neighbors.entry(vert1).or_default().push(vert0);
        }
        if degenerate || vertex_neighbors.is_empty() || vertex_neighbors.values().any(|neighbors| neighbors.len() != 2)
        {
            continue;
        }

        let start_vert = *vertex_neighbors.keys().next().unwrap();
        let mut ordered: Vec<i32> = Vec::with_capacity(vertex_neighbors.len());
        let mut previous = -1i32;
        let mut current = start_vert;
        loop {
            ordered.push(current);
            let neighbors = &vertex_neighbors[&current];
            let next = if neighbors[0] != previous {
                neighbors[0]
            } else {
                neighbors[1]
            };
            previous = current;
            current = next;
            if current == start_vert {
                break;
            }
        }
        if ordered.len() < 3 {
            continue;
        }

        let interior_angle = |corner: i32, previous: i32, next: i32| -> f32 {
            let corner_offset = corner as usize * 3;
            let previous_offset = previous as usize * 3;
            let next_offset = next as usize * 3;
            let to_previous = [
                vertex_positions[previous_offset] - vertex_positions[corner_offset],
                vertex_positions[previous_offset + 1] - vertex_positions[corner_offset + 1],
                vertex_positions[previous_offset + 2] - vertex_positions[corner_offset + 2],
            ];
            let to_next = [
                vertex_positions[next_offset] - vertex_positions[corner_offset],
                vertex_positions[next_offset + 1] - vertex_positions[corner_offset + 1],
                vertex_positions[next_offset + 2] - vertex_positions[corner_offset + 2],
            ];
            let previous_length = squared_length_3d(&to_previous).sqrt();
            let next_length = squared_length_3d(&to_next).sqrt();
            if previous_length < MIN_LOOP_SIDE_LENGTH || next_length < MIN_LOOP_SIDE_LENGTH {
                return 0.0;
            }
            (dot_product_3d(&to_previous, &to_next) / (previous_length * next_length))
                .clamp(-1.0, 1.0)
                .acos()
        };

        let corner_count = ordered.len();
        let reference_angle = interior_angle(ordered[0], ordered[corner_count - 1], ordered[1]);
        let non_uniform = (1..corner_count).any(|corner| {
            let angle = interior_angle(
                ordered[corner],
                ordered[corner - 1],
                ordered[(corner + 1) % corner_count],
            );
            (angle - reference_angle).abs() > ANGLE_TOLERANCE
        });

        if !non_uniform {
            continue;
        }

        // Only a convex loop counts. At a reflex corner, the cross
        // product of the corner's two sides points the other way.
        let crosses: Vec<[f32; 3]> = (0..corner_count)
            .map(|corner| {
                let corner_offset = ordered[corner] as usize * 3;
                let previous_offset = ordered[(corner + corner_count - 1) % corner_count] as usize * 3;
                let next_offset = ordered[(corner + 1) % corner_count] as usize * 3;
                let to_previous_x = vertex_positions[previous_offset] - vertex_positions[corner_offset];
                let to_previous_y = vertex_positions[previous_offset + 1] - vertex_positions[corner_offset + 1];
                let to_previous_z = vertex_positions[previous_offset + 2] - vertex_positions[corner_offset + 2];
                let to_next_x = vertex_positions[next_offset] - vertex_positions[corner_offset];
                let to_next_y = vertex_positions[next_offset + 1] - vertex_positions[corner_offset + 1];
                let to_next_z = vertex_positions[next_offset + 2] - vertex_positions[corner_offset + 2];
                [
                    to_previous_y * to_next_z - to_previous_z * to_next_y,
                    to_previous_z * to_next_x - to_previous_x * to_next_z,
                    to_previous_x * to_next_y - to_previous_y * to_next_x,
                ]
            })
            .collect();

        let reference_cross = crosses
            .iter()
            .find(|cross| cross[0] * cross[0] + cross[1] * cross[1] + cross[2] * cross[2] > CONVEXITY_TOLERANCE);
        let convex = match reference_cross {
            None => false,
            Some(reference) => !crosses.iter().any(|cross| {
                cross[0] * reference[0] + cross[1] * reference[1] + cross[2] * reference[2] < -CONVEXITY_TOLERANCE
            }),
        };

        if convex {
            return vec![MESH_SELECTION_IS_CIRCULARIZABLE.into()];
        }
    }

    vec![]
}

pub(super) fn collect_fill_tokens(
    connectivity: MeshConnectivity,
    edge_selection: &[u8],
    face_selection: &[u8],
    mode_flags: i32,
) -> Vec<String> {
    let MeshConnectivity {
        edge_vertices,
        edges_per_vertex,
        faces_per_edge,
        loop_offsets,
        loop_edges,
        edge_count,
        face_count,
    } = connectivity;
    let mut tokens: Vec<String> = Vec::new();

    if mode_flags & MODE_EDGE != 0 {
        let selected_count = edge_selection.iter().filter(|&&select| select != 0).count();
        if selected_count > 0 {
            let vertex_degree = vertex_degrees_in_selection(edge_selection, edge_vertices, edge_count);
            let components = selected_edge_components(edge_selection, edge_vertices, edges_per_vertex, edge_count);
            let total_components = components.len();
            let mut loop_components = 0;
            let mut chain_endpoints: Vec<[i32; 2]> = Vec::new();
            let mut chain_edges: Vec<&Vec<usize>> = Vec::new();
            for component_edges in &components {
                match component_shape(component_edges, edge_vertices, &vertex_degree) {
                    ComponentShape::Loop => loop_components += 1,
                    ComponentShape::Chain { ends } => {
                        chain_endpoints.push(ends);
                        chain_edges.push(component_edges);
                    }
                    ComponentShape::Other => {}
                }
            }

            // A single closed loop of three or more wire edges can be filled and grid filled.
            if selected_count >= 3 && loop_components == 1 && total_components == 1 {
                let is_wire_loop = (0..edge_count as usize)
                    .filter(|&edge| edge_selection[edge] != 0)
                    .all(|edge| faces_per_edge[edge].is_empty());
                if is_wire_loop {
                    tokens.push(MESH_SELECTION_IS_FILLABLE.into());
                    tokens.push(MESH_SELECTION_IS_GRID_FILLABLE.into());
                }
            }

            // Two chains can be grid filled if their ends are joined
            // by paths of unselected edges with at most one face.
            if chain_endpoints.len() == 2 && total_components == 2 {
                let [first_start, first_end] = chain_endpoints[0];
                let [second_start, second_end] = chain_endpoints[1];

                let reachable = |start: i32| -> HashSet<i32> {
                    let mut visited: HashSet<i32> = HashSet::new();
                    if start < 0 {
                        return visited;
                    }
                    let mut stack = vec![start];
                    while let Some(vert) = stack.pop() {
                        if !visited.insert(vert) {
                            continue;
                        }
                        for &edge in &edges_per_vertex[vert as usize] {
                            if edge_selection[edge as usize] != 0 {
                                continue;
                            }
                            if faces_per_edge[edge as usize].len() > 1 {
                                continue;
                            }
                            let edge_vert0 = edge_vertices[edge as usize * 2];
                            let edge_vert1 = edge_vertices[edge as usize * 2 + 1];
                            let other = if edge_vert0 == vert { edge_vert1 } else { edge_vert0 };
                            if !visited.contains(&other) {
                                stack.push(other);
                            }
                        }
                    }
                    visited
                };

                // If a face touches both chains, the area between them already has faces.
                let chain0_faces: HashSet<i32> = chain_edges[0]
                    .iter()
                    .flat_map(|&edge| faces_per_edge[edge].iter().copied())
                    .collect();
                let chains_share_face = chain_edges[1]
                    .iter()
                    .flat_map(|&edge| faces_per_edge[edge].iter().copied())
                    .any(|face| chain0_faces.contains(&face));
                if !chains_share_face {
                    let from_first_start = reachable(first_start);
                    let from_first_end = reachable(first_end);
                    if (from_first_start.contains(&second_start) && from_first_end.contains(&second_end))
                        || (from_first_start.contains(&second_end) && from_first_end.contains(&second_start))
                    {
                        tokens.push(MESH_SELECTION_IS_GRID_FILLABLE.into());
                    }
                }
            }

            // A single closed loop of edges with one face each can be filled if it is a hole, with its faces
            // outside it. The faces are outside the loop if their boundary has more edges than the loop.
            if selected_count >= 3 && loop_components == 1 && total_components == 1 {
                let all_naked = (0..edge_count as usize)
                    .filter(|&edge| edge_selection[edge] != 0)
                    .all(|edge| faces_per_edge[edge].len() == 1);
                if all_naked {
                    let mut adjacent_faces: HashSet<i32> = HashSet::new();
                    for edge in 0..edge_count as usize {
                        if edge_selection[edge] == 0 {
                            continue;
                        }
                        adjacent_faces.insert(faces_per_edge[edge][0]);
                    }
                    let mut edge_face_counts: HashMap<i32, usize> = HashMap::new();
                    for &face in &adjacent_faces {
                        let face_loops = loop_offsets[face as usize] as usize..loop_offsets[face as usize + 1] as usize;
                        for &loop_edge in &loop_edges[face_loops] {
                            *edge_face_counts.entry(loop_edge).or_insert(0) += 1;
                        }
                    }
                    let boundary_count = edge_face_counts.values().filter(|&&count| count == 1).count();
                    if boundary_count > selected_count {
                        tokens.push(MESH_SELECTION_IS_FILLABLE.into());
                        tokens.push(MESH_SELECTION_IS_GRID_FILLABLE.into());
                    }
                }
            }
        }
    }

    // A connected patch of faces with a single closed boundary can be grid filled. In face mode, the
    // patch is the selected faces, and in edge mode, it is the faces whose edges are all selected.
    if mode_flags & (MODE_FACE | MODE_EDGE) != 0 {
        let is_face_selected = |face: usize| -> bool {
            if mode_flags & MODE_FACE != 0 {
                face_selection[face] != 0
            } else {
                let loop_start = loop_offsets[face] as usize;
                let loop_end = loop_offsets[face + 1] as usize;
                loop_start < loop_end
                    && (loop_start..loop_end).all(|loop_index| edge_selection[loop_edges[loop_index] as usize] != 0)
            }
        };
        // In edge mode, every selected edge must belong to a face
        // of the patch, so that the selection is only the patch.
        let edge_mode_guard_passed = mode_flags & MODE_FACE != 0
            || (0..edge_count as usize)
                .filter(|&edge| edge_selection[edge] != 0)
                .all(|edge| faces_per_edge[edge].iter().any(|&face| is_face_selected(face as usize)));
        let selected_face_count = if edge_mode_guard_passed {
            (0..face_count as usize).filter(|&face| is_face_selected(face)).count()
        } else {
            0
        };
        if selected_face_count >= 1 {
            let mut selected_faces_per_edge = vec![0usize; edge_count as usize];
            for face in 0..face_count as usize {
                if !is_face_selected(face) {
                    continue;
                }
                for loop_index in loop_offsets[face] as usize..loop_offsets[face + 1] as usize {
                    selected_faces_per_edge[loop_edges[loop_index] as usize] += 1;
                }
            }

            let start_face = (0..face_count as usize).find(|&face| is_face_selected(face)).unwrap();
            let mut face_visited = vec![false; face_count as usize];
            let mut stack = vec![start_face];
            while let Some(current_face) = stack.pop() {
                if face_visited[current_face] {
                    continue;
                }
                face_visited[current_face] = true;
                for &loop_edge in
                    &loop_edges[loop_offsets[current_face] as usize..loop_offsets[current_face + 1] as usize]
                {
                    let edge = loop_edge as usize;
                    for &adjacent in &faces_per_edge[edge] {
                        let adjacent = adjacent as usize;
                        if is_face_selected(adjacent) && !face_visited[adjacent] {
                            stack.push(adjacent);
                        }
                    }
                }
            }

            let is_connected = (0..face_count as usize)
                .filter(|&face| is_face_selected(face))
                .all(|face| face_visited[face]);

            // In edge mode, the patch must have an edge between two of its faces,
            // so that the edges of a single face are not taken as a patch.
            let has_grid_interior =
                mode_flags & MODE_FACE != 0 || selected_faces_per_edge.iter().any(|&count| count >= 2);
            if is_connected && has_grid_interior {
                let boundary_edges: Vec<usize> = (0..edge_count as usize)
                    .filter(|&edge| selected_faces_per_edge[edge] == 1)
                    .collect();
                if is_single_closed_loop(&boundary_edges, edge_vertices) {
                    tokens.push(MESH_SELECTION_IS_GRID_FILLABLE.into());
                }
            }
        }
    }

    tokens
}

// A component of the selected edges outlines a patch of faces if every edge belongs to
// an enclosed face, and the edges with one enclosed face form a single closed loop.
pub(super) fn collect_edge_loop_boundary_tokens(
    edge_selection: &[u8],
    edge_vertices: &[i32],
    edges_per_vertex: &[Vec<i32>],
    loop_offsets: &[i32],
    loop_edges: &[i32],
    edge_count: i32,
) -> Vec<String> {
    let face_count = loop_offsets.len().saturating_sub(1);
    if face_count == 0 {
        return vec![];
    }

    let enclosed_face_counts = enclosed_faces_per_edge(edge_selection, loop_offsets, loop_edges, edge_count);
    let mut found_valid = false;
    let mut all_valid = true;

    for component_edges in selected_edge_components(edge_selection, edge_vertices, edges_per_vertex, edge_count) {
        if component_edges.iter().any(|&edge| enclosed_face_counts[edge] == 0) {
            all_valid = false;
            continue;
        }

        let boundary_edges: Vec<usize> = component_edges
            .iter()
            .copied()
            .filter(|&edge| enclosed_face_counts[edge] == 1)
            .collect();
        // If the boundary is more than one loop, the patch has a hole.
        if is_single_closed_loop(&boundary_edges, edge_vertices) {
            found_valid = true;
        } else {
            all_valid = false;
        }
    }

    let mut result = vec![];
    if found_valid {
        result.push(EDGES_SELECTION_HAS_EDGE_LOOP_BOUNDARIES.into());
        if all_valid {
            result.push(EDGES_SELECTION_IS_EDGE_LOOP_BOUNDARIES.into());
        }
    }
    result
}

fn vertex_degrees_in_selection(edge_selection: &[u8], edge_vertices: &[i32], edge_count: i32) -> HashMap<i32, i32> {
    let mut degrees: HashMap<i32, i32> = HashMap::new();
    for edge_index in 0..edge_count as usize {
        if edge_selection[edge_index] == 0 {
            continue;
        }
        *degrees.entry(edge_vertices[edge_index * 2]).or_insert(0) += 1;
        *degrees.entry(edge_vertices[edge_index * 2 + 1]).or_insert(0) += 1;
    }
    degrees
}

fn selected_edge_components(
    edge_selection: &[u8],
    edge_vertices: &[i32],
    edges_per_vertex: &[Vec<i32>],
    edge_count: i32,
) -> Vec<Vec<usize>> {
    let mut edge_visited = vec![false; edge_count as usize];
    let mut components: Vec<Vec<usize>> = Vec::new();

    for start_edge in 0..edge_count as usize {
        if edge_selection[start_edge] == 0 || edge_visited[start_edge] {
            continue;
        }

        let mut component_edges: Vec<usize> = Vec::new();
        let mut stack = vec![start_edge];
        while let Some(current) = stack.pop() {
            if edge_visited[current] {
                continue;
            }
            edge_visited[current] = true;
            component_edges.push(current);
            for endpoint_side in 0..2 {
                let vert = edge_vertices[current * 2 + endpoint_side];
                if vert < 0 {
                    continue;
                }
                for &neighbor_edge in &edges_per_vertex[vert as usize] {
                    if edge_selection[neighbor_edge as usize] != 0 && !edge_visited[neighbor_edge as usize] {
                        stack.push(neighbor_edge as usize);
                    }
                }
            }
        }
        components.push(component_edges);
    }

    components
}

enum ComponentShape {
    Loop,
    Chain { ends: [i32; 2] },
    Other,
}

// A connected component of the selected edges is a loop if each of its vertices has two selected edges, and a chain if
// it has two ends and no vertex with more than two selected edges. The degrees are counted over the whole selection,
// but a component's vertices only have selected edges inside the component, so the degrees are also the component's.
fn component_shape(
    component_edges: &[usize],
    edge_vertices: &[i32],
    vertex_degrees: &HashMap<i32, i32>,
) -> ComponentShape {
    let mut max_degree = 0;
    let mut ends: Vec<i32> = Vec::new();
    let mut seen: HashSet<i32> = HashSet::new();
    for &edge_index in component_edges {
        for endpoint_side in 0..2 {
            let vert_index = edge_vertices[edge_index * 2 + endpoint_side];
            if seen.insert(vert_index) {
                let degree = vertex_degrees.get(&vert_index).copied().unwrap_or(0);
                max_degree = max_degree.max(degree);
                if degree == 1 {
                    ends.push(vert_index);
                }
            }
        }
    }

    match ends[..] {
        [] if max_degree == 2 => ComponentShape::Loop,
        [first, second] if max_degree <= 2 => ComponentShape::Chain { ends: [first, second] },
        _ => ComponentShape::Other,
    }
}

// A face is enclosed if all its edges are selected.
fn enclosed_faces_per_edge(
    edge_selection: &[u8],
    loop_offsets: &[i32],
    loop_edges: &[i32],
    edge_count: i32,
) -> Vec<usize> {
    let face_count = loop_offsets.len().saturating_sub(1);
    let mut counts = vec![0usize; edge_count as usize];
    for face in 0..face_count {
        let face_loops = loop_offsets[face] as usize..loop_offsets[face + 1] as usize;
        if face_loops
            .clone()
            .all(|loop_index| edge_selection[loop_edges[loop_index] as usize] != 0)
        {
            for loop_index in face_loops {
                counts[loop_edges[loop_index] as usize] += 1;
            }
        }
    }
    counts
}

fn is_single_closed_loop(edges: &[usize], edge_vertices: &[i32]) -> bool {
    let Some(&first_edge) = edges.first() else {
        return false;
    };

    let mut neighbors: HashMap<i32, Vec<i32>> = HashMap::new();
    for &edge in edges {
        let vert0 = edge_vertices[edge * 2];
        let vert1 = edge_vertices[edge * 2 + 1];
        neighbors.entry(vert0).or_default().push(vert1);
        neighbors.entry(vert1).or_default().push(vert0);
    }
    if neighbors.values().any(|vert_neighbors| vert_neighbors.len() != 2) {
        return false;
    }

    let mut visited: HashSet<i32> = HashSet::with_capacity(neighbors.len());
    let mut stack = vec![edge_vertices[first_edge * 2]];
    while let Some(vert) = stack.pop() {
        if visited.insert(vert) {
            for &next in &neighbors[&vert] {
                if !visited.contains(&next) {
                    stack.push(next);
                }
            }
        }
    }

    visited.len() == neighbors.len()
}
