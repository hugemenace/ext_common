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

// Exactly one of the first four flags is set, and `MODE_SYNC` is added if UV sync selection is on.
pub(super) const MODE_VERTEX: u8 = 1;
pub(super) const MODE_EDGE: u8 = 2;
pub(super) const MODE_FACE: u8 = 4;
pub(super) const MODE_ISLAND: u8 = 8;
pub(super) const MODE_SYNC: u8 = 16;

// Lengths or areas within this share of each other are equal. It is close to the precision of
// `f32`, so only values that Blender's Select Similar with a threshold of 0 would match are equal.
const SIMILAR_RELATIVE_TOLERANCE: f64 = 1e-5;

// A UV position is keyed by its exact bits, so that loops at the same position have the same key.
pub(super) type UvKey = (u32, u32);

// Loops at the same mesh vertex and UV position are one UV vertex, and loops along the same mesh edge with
// the same UV positions at both ends are one UV edge. An island is a group of faces joined by UV vertices.
pub(super) struct UvTopology {
    pub loop_face: Vec<usize>,
    pub loop_next: Vec<usize>,
    pub loop_uv_vertex: Vec<usize>,
    pub loop_uv_edge: Vec<usize>,
    pub uv_vertex_count: usize,
    pub uv_edge_count: usize,
    pub face_island: Vec<usize>,
    pub island_count: usize,
}

impl UvTopology {
    pub fn build(
        loop_vert_indices: &[i32],
        loop_edge_indices: &[i32],
        loop_uvs: &[f32],
        face_loop_offsets: &[i32],
    ) -> Self {
        let loop_count = loop_vert_indices.len();
        let face_count = face_loop_offsets.len().saturating_sub(1);

        let uv_key = |loop_index: usize| -> UvKey {
            (
                loop_uvs[loop_index * 2].to_bits(),
                loop_uvs[loop_index * 2 + 1].to_bits(),
            )
        };

        let mut loop_face = vec![0; loop_count];
        let mut loop_next = vec![0; loop_count];
        for face_index in 0..face_count {
            let start = face_loop_offsets[face_index] as usize;
            let end = face_loop_offsets[face_index + 1] as usize;
            for loop_index in start..end {
                loop_face[loop_index] = face_index;
                loop_next[loop_index] = if loop_index + 1 == end { start } else { loop_index + 1 };
            }
        }

        let mut uv_vertex_ids: HashMap<(i32, UvKey), usize> = HashMap::new();
        let loop_uv_vertex: Vec<usize> = (0..loop_count)
            .map(|loop_index| {
                let next_id = uv_vertex_ids.len();
                *uv_vertex_ids
                    .entry((loop_vert_indices[loop_index], uv_key(loop_index)))
                    .or_insert(next_id)
            })
            .collect();

        let mut uv_edge_ids: HashMap<(i32, UvKey, UvKey), usize> = HashMap::new();
        let loop_uv_edge: Vec<usize> = (0..loop_count)
            .map(|loop_index| {
                let a = uv_key(loop_index);
                let b = uv_key(loop_next[loop_index]);
                let key = (loop_edge_indices[loop_index], a.min(b), a.max(b));
                let next_id = uv_edge_ids.len();
                *uv_edge_ids.entry(key).or_insert(next_id)
            })
            .collect();

        let mut islands = UnionFind::new(face_count);
        let mut uv_vertex_first_face: Vec<Option<usize>> = vec![None; uv_vertex_ids.len()];
        for loop_index in 0..loop_count {
            let face_index = loop_face[loop_index];
            match uv_vertex_first_face[loop_uv_vertex[loop_index]] {
                Some(first_face) => islands.union(first_face, face_index),
                None => uv_vertex_first_face[loop_uv_vertex[loop_index]] = Some(face_index),
            }
        }
        let (face_island, island_count) = islands.compact();

        Self {
            loop_face,
            loop_next,
            loop_uv_vertex,
            loop_uv_edge,
            uv_vertex_count: uv_vertex_ids.len(),
            uv_edge_count: uv_edge_ids.len(),
            face_island,
            island_count,
        }
    }

    pub fn face_count(&self) -> usize {
        self.face_island.len()
    }

    // The two UV vertices at either end of the UV edge that starts at `loop_index`.
    pub fn loop_edge_vertices(&self, loop_index: usize) -> (usize, usize) {
        (
            self.loop_uv_vertex[loop_index],
            self.loop_uv_vertex[self.loop_next[loop_index]],
        )
    }
}

// An element's flag is set if the flag of any of its loops is.
pub(super) fn group_any(loop_element: &[usize], element_count: usize, loop_flags: &[u8]) -> Vec<bool> {
    let mut element_flags = vec![false; element_count];
    for (loop_index, &element) in loop_element.iter().enumerate() {
        element_flags[element] |= loop_flags[loop_index] != 0;
    }

    element_flags
}

pub(super) fn has_similar_value(values: &[f64], selected: &[bool]) -> bool {
    let mut selected_values: Vec<f64> = Vec::new();
    let mut unselected_values: Vec<f64> = Vec::new();
    for (&value, &is_selected) in values.iter().zip(selected) {
        if is_selected {
            selected_values.push(value);
        } else {
            unselected_values.push(value);
        }
    }
    unselected_values.sort_by(|a, b| a.total_cmp(b));

    selected_values.iter().any(|&value| {
        let index = unselected_values.partition_point(|&other| other < value);
        let neighbours = [index.checked_sub(1), Some(index)];
        neighbours
            .into_iter()
            .flatten()
            .filter_map(|neighbour| unselected_values.get(neighbour))
            .any(|&other| is_similar(value, other))
    })
}

fn is_similar(a: f64, b: f64) -> bool {
    (a - b).abs() <= SIMILAR_RELATIVE_TOLERANCE * a.abs().max(b.abs()) + f64::EPSILON
}

pub(super) fn uv_at(loop_uvs: &[f32], loop_index: usize) -> (f64, f64) {
    (loop_uvs[loop_index * 2] as f64, loop_uvs[loop_index * 2 + 1] as f64)
}

pub(super) fn position_at(loop_positions: &[f32], loop_index: usize) -> [f64; 3] {
    let offset = loop_index * 3;
    [
        loop_positions[offset] as f64,
        loop_positions[offset + 1] as f64,
        loop_positions[offset + 2] as f64,
    ]
}

// The area is negative if the face is wound clockwise in UV space.
pub(super) fn signed_uv_area(loop_uvs: &[f32], start: usize, end: usize) -> f64 {
    let mut twice_area = 0.0;
    for loop_index in start..end {
        let next_index = if loop_index + 1 == end { start } else { loop_index + 1 };
        let (x0, y0) = uv_at(loop_uvs, loop_index);
        let (x1, y1) = uv_at(loop_uvs, next_index);
        twice_area += x0 * y1 - x1 * y0;
    }

    twice_area * 0.5
}

// Newell's method also gives the area of a face that is not flat.
pub(super) fn face_area_3d(loop_positions: &[f32], start: usize, end: usize) -> f64 {
    let mut normal = [0.0; 3];
    for loop_index in start..end {
        let next_index = if loop_index + 1 == end { start } else { loop_index + 1 };
        let a = position_at(loop_positions, loop_index);
        let b = position_at(loop_positions, next_index);
        normal[0] += (a[1] - b[1]) * (a[2] + b[2]);
        normal[1] += (a[2] - b[2]) * (a[0] + b[0]);
        normal[2] += (a[0] - b[0]) * (a[1] + b[1]);
    }

    (normal[0] * normal[0] + normal[1] * normal[1] + normal[2] * normal[2]).sqrt() * 0.5
}

struct UnionFind {
    parent: Vec<usize>,
}

impl UnionFind {
    fn new(count: usize) -> Self {
        Self {
            parent: (0..count).collect(),
        }
    }

    fn find(&mut self, mut index: usize) -> usize {
        while self.parent[index] != index {
            self.parent[index] = self.parent[self.parent[index]];
            index = self.parent[index];
        }

        index
    }

    fn union(&mut self, a: usize, b: usize) {
        let root_a = self.find(a);
        let root_b = self.find(b);
        if root_a != root_b {
            self.parent[root_b] = root_a;
        }
    }

    // Numbers the groups from 0, with no gaps.
    fn compact(&mut self) -> (Vec<usize>, usize) {
        let mut group_ids: HashMap<usize, usize> = HashMap::new();
        let groups = (0..self.parent.len())
            .map(|index| {
                let root = self.find(index);
                let next_id = group_ids.len();
                *group_ids.entry(root).or_insert(next_id)
            })
            .collect();

        (groups, group_ids.len())
    }
}
