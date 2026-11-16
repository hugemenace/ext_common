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

use super::common::uv_at;
use std::collections::HashMap;

// The grid has at most this many cells along each axis, so that one very large triangle cannot cover millions of cells.
const MAX_CELLS_PER_AXIS: f64 = 256.0;
// Two triangles only overlap if they overlap by more than this share of their
// size. Faces that only touch along an edge or at a vertex overlap by nothing.
const OVERLAP_RELATIVE_EPSILON: f64 = 1e-6;

type Point = (f64, f64);

struct Triangle {
    face: usize,
    points: [Point; 3],
    min: Point,
    max: Point,
}

impl Triangle {
    fn new(face: usize, points: [Point; 3]) -> Self {
        let min = (
            points.iter().map(|point| point.0).fold(f64::MAX, f64::min),
            points.iter().map(|point| point.1).fold(f64::MAX, f64::min),
        );
        let max = (
            points.iter().map(|point| point.0).fold(f64::MIN, f64::max),
            points.iter().map(|point| point.1).fold(f64::MIN, f64::max),
        );

        Self { face, points, min, max }
    }

    fn size(&self) -> f64 {
        (self.max.0 - self.min.0).max(self.max.1 - self.min.1)
    }

    fn twice_area(&self) -> f64 {
        let [a, b, c] = self.points;
        (b.0 - a.0) * (c.1 - a.1) - (c.0 - a.0) * (b.1 - a.1)
    }
}

// Faces are split into triangle fans, so a concave ngon is only approximated. Faces in
// the same island are compared too, so that an island that overlaps itself is found.
pub(super) fn has_overlapping_faces(loop_uvs: &[f32], face_loop_offsets: &[i32]) -> bool {
    let triangles = triangulate(loop_uvs, face_loop_offsets);
    if triangles.len() < 2 {
        return false;
    }

    let bounds_min = (
        triangles.iter().map(|triangle| triangle.min.0).fold(f64::MAX, f64::min),
        triangles.iter().map(|triangle| triangle.min.1).fold(f64::MAX, f64::min),
    );
    let bounds_max = (
        triangles.iter().map(|triangle| triangle.max.0).fold(f64::MIN, f64::max),
        triangles.iter().map(|triangle| triangle.max.1).fold(f64::MIN, f64::max),
    );
    let bounds_size = (bounds_max.0 - bounds_min.0).max(bounds_max.1 - bounds_min.1);
    let average_size = triangles.iter().map(Triangle::size).sum::<f64>() / triangles.len() as f64;
    let cell_size = average_size.max(bounds_size / MAX_CELLS_PER_AXIS);
    if cell_size <= 0.0 {
        return false;
    }

    let cell = |value: f64, origin: f64| ((value - origin) / cell_size).floor() as i64;

    let mut grid: HashMap<(i64, i64), Vec<usize>> = HashMap::new();
    for (index, triangle) in triangles.iter().enumerate() {
        for cell_x in cell(triangle.min.0, bounds_min.0)..=cell(triangle.max.0, bounds_min.0) {
            for cell_y in cell(triangle.min.1, bounds_min.1)..=cell(triangle.max.1, bounds_min.1) {
                let bucket = grid.entry((cell_x, cell_y)).or_default();
                let overlaps = bucket.iter().any(|&other| {
                    let other = &triangles[other];
                    other.face != triangle.face && triangles_overlap(triangle, other)
                });
                if overlaps {
                    return true;
                }
                bucket.push(index);
            }
        }
    }

    false
}

fn triangulate(loop_uvs: &[f32], face_loop_offsets: &[i32]) -> Vec<Triangle> {
    let mut triangles = Vec::new();

    for face_index in 0..face_loop_offsets.len().saturating_sub(1) {
        let start = face_loop_offsets[face_index] as usize;
        let end = face_loop_offsets[face_index + 1] as usize;
        for loop_index in start + 1..end.saturating_sub(1) {
            let points = [
                uv_at(loop_uvs, start),
                uv_at(loop_uvs, loop_index),
                uv_at(loop_uvs, loop_index + 1),
            ];
            let triangle = Triangle::new(face_index, points);
            if triangle.twice_area().abs() > f64::EPSILON * triangle.size() * triangle.size() {
                triangles.push(triangle);
            }
        }
    }

    triangles
}

fn triangles_overlap(a: &Triangle, b: &Triangle) -> bool {
    let epsilon = OVERLAP_RELATIVE_EPSILON * a.size().max(b.size());

    if a.max.0 - b.min.0 <= epsilon || b.max.0 - a.min.0 <= epsilon {
        return false;
    }
    if a.max.1 - b.min.1 <= epsilon || b.max.1 - a.min.1 <= epsilon {
        return false;
    }

    for triangle in [a, b] {
        for index in 0..3 {
            let point = triangle.points[index];
            let next_point = triangle.points[(index + 1) % 3];
            let axis = (point.1 - next_point.1, next_point.0 - point.0);
            let length = axis.0.hypot(axis.1);
            if length == 0.0 {
                continue;
            }

            let (min_a, max_a) = project(a, axis);
            let (min_b, max_b) = project(b, axis);
            let depth = (max_a.min(max_b) - min_a.max(min_b)) / length;
            if depth <= epsilon {
                return false;
            }
        }
    }

    true
}

fn project(triangle: &Triangle, axis: Point) -> (f64, f64) {
    let values = triangle.points.map(|point| point.0 * axis.0 + point.1 * axis.1);

    (
        values.iter().copied().fold(f64::MAX, f64::min),
        values.iter().copied().fold(f64::MIN, f64::max),
    )
}
