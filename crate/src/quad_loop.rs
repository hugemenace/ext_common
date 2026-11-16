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

use std::collections::HashSet;
use std::hash::Hash;

// The mesh analysis for predictions holds indices as `i32`, and the selection tools hold them as `usize`.
pub trait MeshIndex: Copy + Eq + Hash {
    fn index(self) -> usize;
}

impl MeshIndex for usize {
    fn index(self) -> usize {
        self
    }
}

impl MeshIndex for i32 {
    fn index(self) -> usize {
        self as usize
    }
}

// Blender's loop select continues from an edge through a vertex to the edge across from it. If the edge has `n` faces,
// which is one or two, the vertex must have `n + 1` other edges. Of those, `n` are side edges that each share a face
// with the edge, and the one left is the edge to continue along, whose faces must all belong to the side edges.
pub fn quad_loop_step<I: MeshIndex>(edge: I, vert: I, edge_faces: &[Vec<I>], vert_edges: &[Vec<I>]) -> Option<I> {
    let faces = &edge_faces[edge.index()];
    let other_edges: Vec<I> = vert_edges[vert.index()]
        .iter()
        .copied()
        .filter(|&other| other != edge)
        .collect();

    if !(1..=2).contains(&faces.len()) || other_edges.len() != faces.len() + 1 {
        return None;
    }

    let mut side_faces: HashSet<I> = HashSet::new();
    let mut continuation: Option<I> = None;
    let mut side_count = 0;

    for &other in &other_edges {
        if edge_faces[other.index()].iter().any(|face| faces.contains(face)) {
            side_count += 1;
            side_faces.extend(edge_faces[other.index()].iter().copied());
        } else {
            if continuation.is_some() {
                return None;
            }
            continuation = Some(other);
        }
    }

    if side_count != faces.len() {
        return None;
    }

    let continuation = continuation?;
    if !edge_faces[continuation.index()]
        .iter()
        .all(|face| side_faces.contains(face))
    {
        return None;
    }

    Some(continuation)
}
