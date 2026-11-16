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

use super::common::{DISSOLVE_ANGLE_RADIANS, MIN_DIRECTION_LENGTH, dot_product_3d, squared_length_3d};
use crate::predict::tokens::*;
use std::collections::HashMap;

// Two selected vertices overlap if they are closer than 0.1 mm. The vertices are put in a grid of cells
// that size, so each one is only compared with the vertices in its own cell and the 26 cells around it.
pub(super) fn collect_vertex_overlap_tokens(
    vertex_positions: &[f32],
    vertex_selection: &[u8],
    vert_count: i32,
) -> Vec<String> {
    const OVERLAP_SNAP: f32 = 10_000.0;
    const THRESHOLD_SQUARED: f32 = 0.0001 * 0.0001;

    let mut grid: HashMap<(i32, i32, i32), Vec<i32>> = HashMap::new();

    for vert in 0..vert_count as usize {
        if vertex_selection[vert] == 0 {
            continue;
        }
        let x = vertex_positions[vert * 3];
        let y = vertex_positions[vert * 3 + 1];
        let z = vertex_positions[vert * 3 + 2];
        let cell_x = (x * OVERLAP_SNAP).floor() as i32;
        let cell_y = (y * OVERLAP_SNAP).floor() as i32;
        let cell_z = (z * OVERLAP_SNAP).floor() as i32;

        for offset_x in -1i32..=1 {
            for offset_y in -1i32..=1 {
                for offset_z in -1i32..=1 {
                    if let Some(bucket) = grid.get(&(cell_x + offset_x, cell_y + offset_y, cell_z + offset_z)) {
                        for &other_vert in bucket {
                            let other_x = vertex_positions[other_vert as usize * 3];
                            let other_y = vertex_positions[other_vert as usize * 3 + 1];
                            let other_z = vertex_positions[other_vert as usize * 3 + 2];
                            let distance_squared = (x - other_x) * (x - other_x)
                                + (y - other_y) * (y - other_y)
                                + (z - other_z) * (z - other_z);
                            if distance_squared < THRESHOLD_SQUARED {
                                return vec![SELECTION_HAS_VERTEX_OVERLAPS.into()];
                            }
                        }
                    }
                }
            }
        }
        grid.entry((cell_x, cell_y, cell_z)).or_default().push(vert as i32);
    }

    vec![]
}

pub(super) fn collect_element_count_tokens(vert_count: i32, edge_count: i32, face_count: i32) -> Vec<String> {
    let mut tokens: Vec<String> = Vec::new();

    if vert_count == 1 {
        tokens.push(MESH_HAS_SINGLE_VERTEX.into());
    }
    if vert_count > 1 {
        tokens.push(MESH_HAS_MULTIPLE_VERTICES.into());
    }
    if edge_count == 1 {
        tokens.push(MESH_HAS_SINGLE_EDGE.into());
    }
    if edge_count > 1 {
        tokens.push(MESH_HAS_MULTIPLE_EDGES.into());
    }
    if face_count == 1 {
        tokens.push(MESH_HAS_SINGLE_FACE.into());
    }
    if face_count > 1 {
        tokens.push(MESH_HAS_MULTIPLE_FACES.into());
    }

    tokens
}

pub(super) fn collect_edge_mark_tokens(
    edge_seam: &[u8],
    edge_sharp: &[u8],
    edge_crease: &[f32],
    edge_bevel: &[f32],
) -> Vec<String> {
    let mut tokens: Vec<String> = Vec::new();

    let mut has_seam = false;
    let mut has_sharp = false;
    let mut has_crease = false;
    let mut has_bevel = false;

    for edge_index in 0..edge_seam.len() {
        if !has_seam && edge_seam[edge_index] != 0 {
            has_seam = true;
        }
        if !has_sharp && edge_sharp[edge_index] != 0 {
            has_sharp = true;
        }
        if !has_crease && edge_crease[edge_index] > 0.0 {
            has_crease = true;
        }
        if !has_bevel && edge_bevel[edge_index] > 0.0 {
            has_bevel = true;
        }
        if has_seam && has_sharp && has_crease && has_bevel {
            break;
        }
    }

    if has_seam {
        tokens.push(MESH_HAS_EDGE_SEAMS.into());
    }
    if has_sharp {
        tokens.push(MESH_HAS_EDGE_SHARPS.into());
    }
    if has_crease {
        tokens.push(MESH_HAS_EDGE_CREASES.into());
    }
    if has_bevel {
        tokens.push(MESH_HAS_EDGE_BEVELS.into());
    }
    if has_seam || has_sharp || has_crease || has_bevel {
        tokens.push(MESH_HAS_EDGE_MARKS.into());
    }

    tokens
}

pub(super) fn has_dissolvable_selected_vertex(
    vertex_selection: &[u8],
    vertex_positions: &[f32],
    edge_vertices: &[i32],
    edges_per_vertex: &[Vec<i32>],
    vert_count: i32,
) -> bool {
    for vert in 0..vert_count as usize {
        if vertex_selection[vert] == 0 {
            continue;
        }
        let vert_edges = &edges_per_vertex[vert];
        if vert_edges.len() != 2 {
            continue;
        }
        let edge0 = vert_edges[0] as usize;
        let edge1 = vert_edges[1] as usize;
        let edge0_start = edge_vertices[edge0 * 2];
        let edge0_end = edge_vertices[edge0 * 2 + 1];
        let neighbor0 = if edge0_start == vert as i32 {
            edge0_end
        } else {
            edge0_start
        };
        let edge1_start = edge_vertices[edge1 * 2];
        let edge1_end = edge_vertices[edge1 * 2 + 1];
        let neighbor1 = if edge1_start == vert as i32 {
            edge1_end
        } else {
            edge1_start
        };
        if neighbor0 < 0 || neighbor1 < 0 {
            continue;
        }
        let position_x = vertex_positions[vert * 3];
        let position_y = vertex_positions[vert * 3 + 1];
        let position_z = vertex_positions[vert * 3 + 2];
        let to_neighbor0 = [
            vertex_positions[neighbor0 as usize * 3] - position_x,
            vertex_positions[neighbor0 as usize * 3 + 1] - position_y,
            vertex_positions[neighbor0 as usize * 3 + 2] - position_z,
        ];
        let to_neighbor1 = [
            vertex_positions[neighbor1 as usize * 3] - position_x,
            vertex_positions[neighbor1 as usize * 3 + 1] - position_y,
            vertex_positions[neighbor1 as usize * 3 + 2] - position_z,
        ];
        let length0 = squared_length_3d(&to_neighbor0).sqrt();
        let length1 = squared_length_3d(&to_neighbor1).sqrt();
        if length0 < MIN_DIRECTION_LENGTH || length1 < MIN_DIRECTION_LENGTH {
            continue;
        }
        let cosine = (dot_product_3d(&to_neighbor0, &to_neighbor1) / (length0 * length1)).clamp(-1.0, 1.0);
        if (-cosine).acos() <= DISSOLVE_ANGLE_RADIANS {
            return true;
        }
    }

    false
}

pub(super) fn has_dissolvable_selected_edge(
    edge_selection: &[u8],
    faces_per_edge: &[Vec<i32>],
    face_normals: &[f32],
    edge_count: i32,
) -> bool {
    for edge_index in 0..edge_count as usize {
        if edge_selection[edge_index] == 0 {
            continue;
        }
        let linked = &faces_per_edge[edge_index];
        if linked.len() != 2 {
            continue;
        }
        let face0 = linked[0] as usize;
        let face1 = linked[1] as usize;
        let normal0 = &face_normals[face0 * 3..face0 * 3 + 3];
        let normal1 = &face_normals[face1 * 3..face1 * 3 + 3];
        let length0 = squared_length_3d(normal0).sqrt();
        let length1 = squared_length_3d(normal1).sqrt();
        if length0 < MIN_DIRECTION_LENGTH || length1 < MIN_DIRECTION_LENGTH {
            continue;
        }
        let cosine = (dot_product_3d(normal0, normal1) / (length0 * length1)).clamp(-1.0, 1.0);
        if cosine.acos() <= DISSOLVE_ANGLE_RADIANS {
            return true;
        }
    }

    false
}
