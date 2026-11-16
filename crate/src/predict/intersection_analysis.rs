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

use crate::predict::tokens::*;
use numpy::PyReadonlyArray1;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use rayon::prelude::*;

// Two meshes meet if they are closer than this share of the size of the box that holds both.
const CONTACT_TOLERANCE: f64 = 1e-6;
// The smallest tolerance, so meshes far smaller than a unit still get one.
const MIN_TOLERANCE: f64 = 1e-12;
const MATRIX_SIZE: usize = 16;
const MIN_FACE_CORNERS: usize = 3;
// The most triangles in a leaf of the bounding volume tree.
const LEAF_SIZE: usize = 4;
// The ray that tests whether a point is inside a mesh is cast in this direction, which is unlikely to run exactly
// along an edge or through a vertex of a modelled mesh, where a crossing could be counted twice or not at all.
const RAY_DIRECTION: Vector = [0.8017837, 0.5345225, 0.2672612];

type Vector = [f64; 3];
type Triangle = [Vector; 3];

// The active mesh is set first, then each other selected mesh is added. A mesh meets
// the active mesh if their surfaces cross or touch, or if one is inside the other.
#[pyclass]
#[derive(Default)]
pub struct MeshIntersectionAnalyser {
    active: Option<Triangles>,
    meets_active: Vec<bool>,
}

#[pymethods]
impl MeshIntersectionAnalyser {
    #[new]
    fn new() -> Self {
        Self::default()
    }

    // `positions` holds three coordinates per vertex in the object's own space, and `matrix` the object's 4x4 world
    // matrix, row by row. `corner_verts` holds each face corner's vertex, and each face's corners start at
    // `face_starts[face]` and run to the next face's start, as Blender's `.corner_vert` and `loop_start` give them.
    fn set_active(
        &mut self,
        positions: PyReadonlyArray1<'_, f32>,
        corner_verts: PyReadonlyArray1<'_, i32>,
        face_starts: PyReadonlyArray1<'_, i32>,
        matrix: PyReadonlyArray1<'_, f64>,
    ) -> PyResult<()> {
        let mesh = Triangles::new(
            slice(&positions)?,
            slice(&corner_verts)?,
            slice(&face_starts)?,
            slice(&matrix)?,
        )?;
        self.active = Some(mesh);
        self.meets_active.clear();

        Ok(())
    }

    fn add_mesh(
        &mut self,
        positions: PyReadonlyArray1<'_, f32>,
        corner_verts: PyReadonlyArray1<'_, i32>,
        face_starts: PyReadonlyArray1<'_, i32>,
        matrix: PyReadonlyArray1<'_, f64>,
    ) -> PyResult<()> {
        let Some(active) = &self.active else {
            return Err(PyValueError::new_err(
                "The active mesh must be set before the other meshes",
            ));
        };

        let mesh = Triangles::new(
            slice(&positions)?,
            slice(&corner_verts)?,
            slice(&face_starts)?,
            slice(&matrix)?,
        )?;
        self.meets_active.push(meet(active, &mesh));

        Ok(())
    }

    fn analyse(&self) -> Vec<String> {
        let mut tokens: Vec<String> = Vec::new();

        if !self.meets_active.is_empty() && self.meets_active.iter().all(|&meets| meets) {
            tokens.push(INTERSECTION_WITH_ACTIVE.into());
        }

        tokens
    }
}

fn slice<'a, T: numpy::Element>(array: &'a PyReadonlyArray1<'_, T>) -> PyResult<&'a [T]> {
    array
        .as_slice()
        .map_err(|_| PyValueError::new_err("Each array must be contiguous"))
}

#[derive(Clone, Copy)]
struct Bounds {
    low: Vector,
    high: Vector,
}

impl Bounds {
    fn around(points: impl IntoIterator<Item = Vector>) -> Option<Self> {
        let mut points = points.into_iter();
        let first = points.next()?;

        Some(points.fold(
            Self {
                low: first,
                high: first,
            },
            |bounds, point| Self {
                low: [0, 1, 2].map(|axis| bounds.low[axis].min(point[axis])),
                high: [0, 1, 2].map(|axis| bounds.high[axis].max(point[axis])),
            },
        ))
    }

    fn grown(&self, margin: f64) -> Self {
        Self {
            low: self.low.map(|value| value - margin),
            high: self.high.map(|value| value + margin),
        }
    }

    fn overlap(&self, other: &Self) -> Option<Self> {
        let low = [0, 1, 2].map(|axis| self.low[axis].max(other.low[axis]));
        let high = [0, 1, 2].map(|axis| self.high[axis].min(other.high[axis]));

        (0..3).all(|axis| low[axis] <= high[axis]).then_some(Self { low, high })
    }

    fn union(&self, other: &Self) -> Self {
        Self {
            low: [0, 1, 2].map(|axis| self.low[axis].min(other.low[axis])),
            high: [0, 1, 2].map(|axis| self.high[axis].max(other.high[axis])),
        }
    }

    fn size(&self) -> f64 {
        length(subtract(self.high, self.low))
    }
}

pub struct Triangles {
    positions: Vec<Vector>,
    corners: Vec<[usize; 3]>,
    bounds: Option<Bounds>,
}

impl Triangles {
    pub fn new(positions: &[f32], corner_verts: &[i32], face_starts: &[i32], matrix: &[f64]) -> PyResult<Self> {
        if !positions.len().is_multiple_of(3) || matrix.len() != MATRIX_SIZE {
            return Err(PyValueError::new_err("The arrays' lengths do not describe a mesh"));
        }

        let positions: Vec<Vector> = positions
            .as_chunks::<3>()
            .0
            .par_iter()
            .map(|&[x, y, z]| transformed(matrix, [f64::from(x), f64::from(y), f64::from(z)]))
            .collect();
        let corner_verts: Vec<usize> = corner_verts
            .iter()
            .map(|&vertex| {
                usize::try_from(vertex)
                    .ok()
                    .filter(|&index| index < positions.len())
                    .ok_or_else(|| PyValueError::new_err(format!("Index {vertex} is out of range")))
            })
            .collect::<PyResult<_>>()?;

        let ends = face_starts.iter().skip(1).copied().chain([corner_verts.len() as i32]);
        let faces: Vec<(usize, usize)> = face_starts
            .iter()
            .zip(ends)
            .map(|(&start, end)| {
                let (Ok(start), Ok(end)) = (usize::try_from(start), usize::try_from(end)) else {
                    return Err(PyValueError::new_err("A face starts before the first corner"));
                };

                if end < start + MIN_FACE_CORNERS || end > corner_verts.len() {
                    return Err(PyValueError::new_err("A face has fewer than three corners"));
                }

                Ok((start, end))
            })
            .collect::<PyResult<_>>()?;

        let corners = faces
            .par_iter()
            .fold(Vec::new, |mut corners, &(start, end)| {
                triangulate_into(&corner_verts[start..end], &positions, &mut corners);
                corners
            })
            .reduce(Vec::new, |mut first, second| {
                first.extend(second);
                first
            });
        let bounds = Bounds::around(corners.iter().flatten().map(|&vertex| positions[vertex]));

        Ok(Self {
            positions,
            corners,
            bounds,
        })
    }

    fn triangle(&self, index: usize) -> Triangle {
        self.corners[index].map(|vertex| self.positions[vertex])
    }

    // Every edge borders exactly two triangles, so the mesh has an inside. The diagonals that split its faces into
    // triangles border two triangles too. The edges are sorted, so each edge's copies are next to each other.
    fn is_closed(&self) -> bool {
        let mut edges: Vec<(usize, usize)> = self
            .corners
            .iter()
            .flat_map(|corner| {
                [0, 1, 2].map(|index| {
                    let (first, second) = (corner[index], corner[(index + 1) % 3]);
                    (first.min(second), first.max(second))
                })
            })
            .collect();
        edges.par_sort_unstable();

        edges
            .chunk_by(|first, second| first == second)
            .all(|copies| copies.len() == 2)
    }
}

// A mesh with no triangles, such as an edge chain, has no surface or inside, so it meets nothing.
pub fn meet(first: &Triangles, second: &Triangles) -> bool {
    let (Some(first_bounds), Some(second_bounds)) = (first.bounds, second.bounds) else {
        return false;
    };

    let tolerance = (first_bounds.union(&second_bounds).size() * CONTACT_TOLERANCE).max(MIN_TOLERANCE);
    let Some(overlap) = first_bounds.grown(tolerance).overlap(&second_bounds.grown(tolerance)) else {
        return false;
    };

    surfaces_meet(first, second, &overlap, tolerance) || contains(first, second) || contains(second, first)
}

// If the surfaces do not meet, the inner mesh is either wholly inside the outer mesh or
// wholly outside it, so one of its vertices tells which. Only a closed mesh has an inside.
fn contains(outer: &Triangles, inner: &Triangles) -> bool {
    inner
        .corners
        .first()
        .is_some_and(|corner| outer.is_closed() && is_inside(inner.positions[corner[0]], outer))
}

// Only the triangles near the overlap of the meshes' bounds can meet. The triangles
// there of whichever mesh has fewer are held in a bounding volume tree, so each of
// the other mesh's triangles is only tested against those whose bounds it overlaps.
fn surfaces_meet(first: &Triangles, second: &Triangles, overlap: &Bounds, tolerance: f64) -> bool {
    let near = |mesh: &Triangles| -> Vec<(usize, Bounds)> {
        (0..mesh.corners.len())
            .into_par_iter()
            .filter_map(|index| {
                let bounds = Bounds::around(mesh.triangle(index))?.grown(tolerance);
                bounds.overlap(overlap).map(|_| (index, bounds))
            })
            .collect()
    };

    let first_near = near(first);
    let second_near = near(second);

    if first_near.is_empty() || second_near.is_empty() {
        return false;
    }

    let ((held, held_near), (tested, tested_near)) = if first_near.len() <= second_near.len() {
        ((first, first_near), (second, second_near))
    } else {
        ((second, second_near), (first, first_near))
    };
    let tree = BoundsTree::new(&held_near.iter().map(|&(_, bounds)| bounds).collect::<Vec<_>>());

    tested_near.par_iter().any(|&(index, bounds)| {
        let triangle = tested.triangle(index);

        tree.any_overlapping(&bounds, |item| {
            triangles_meet(&held.triangle(held_near[item].0), &triangle, tolerance)
        })
    })
}

struct Node {
    bounds: Bounds,
    // A leaf holds the items from `start` to `end` in `items`. Any other node holds its two children's indices.
    start: usize,
    end: usize,
    children: Option<(usize, usize)>,
}

struct BoundsTree {
    nodes: Vec<Node>,
    items: Vec<usize>,
}

impl BoundsTree {
    fn new(bounds: &[Bounds]) -> Self {
        let mut tree = Self {
            nodes: Vec::new(),
            items: (0..bounds.len()).collect(),
        };
        tree.build(bounds, 0, bounds.len());

        tree
    }

    // Each node's items are split at the median of their centres along the longest side of the node's bounds.
    fn build(&mut self, bounds: &[Bounds], start: usize, end: usize) -> usize {
        let node_bounds = self.items[start + 1..end]
            .iter()
            .fold(bounds[self.items[start]], |union, &item| union.union(&bounds[item]));
        let index = self.nodes.len();
        self.nodes.push(Node {
            bounds: node_bounds,
            start,
            end,
            children: None,
        });

        if end - start <= LEAF_SIZE {
            return index;
        }

        let extent = subtract(node_bounds.high, node_bounds.low);
        let axis = (0..3)
            .max_by(|&first, &second| extent[first].total_cmp(&extent[second]))
            .unwrap_or(0);
        let centre = |item: &usize| bounds[*item].low[axis] + bounds[*item].high[axis];
        let middle = (start + end) / 2;
        self.items[start..end]
            .select_nth_unstable_by(middle - start, |first, second| centre(first).total_cmp(&centre(second)));

        let left = self.build(bounds, start, middle);
        let right = self.build(bounds, middle, end);
        self.nodes[index].children = Some((left, right));

        index
    }

    fn any_overlapping(&self, bounds: &Bounds, mut test: impl FnMut(usize) -> bool) -> bool {
        let mut stack = vec![0];

        while let Some(index) = stack.pop() {
            let node = &self.nodes[index];

            if node.bounds.overlap(bounds).is_none() {
                continue;
            }

            match node.children {
                Some((left, right)) => stack.extend([left, right]),
                None => {
                    if self.items[node.start..node.end].iter().any(|&item| test(item)) {
                        return true;
                    }
                }
            }
        }

        false
    }
}

// Two triangles are apart if their projections onto some axis are further apart than the
// tolerance. The axes that can separate them are their normals, the cross products of their
// edges, and, for triangles on one plane, the directions across each edge within that plane.
pub fn triangles_meet(first: &Triangle, second: &Triangle, tolerance: f64) -> bool {
    let first_edges = edges(first);
    let second_edges = edges(second);
    let first_normal = cross(first_edges[0], first_edges[1]);
    let second_normal = cross(second_edges[0], second_edges[1]);

    let normals = [first_normal, second_normal].into_iter();
    let edge_crossings = first_edges
        .into_iter()
        .flat_map(|first_edge| second_edges.map(|second_edge| cross(first_edge, second_edge)));
    let in_plane = (0..3).flat_map(|index| {
        [
            cross(first_normal, first_edges[index]),
            cross(second_normal, second_edges[index]),
        ]
    });

    normals
        .chain(edge_crossings)
        .chain(in_plane)
        .filter_map(normalized)
        .all(|axis| {
            let (first_low, first_high) = projection(first, axis);
            let (second_low, second_high) = projection(second, axis);

            first_high >= second_low - tolerance && second_high >= first_low - tolerance
        })
}

// A point is inside a closed mesh if a ray from it crosses the mesh's surface an odd number of times.
pub fn is_inside(point: Vector, mesh: &Triangles) -> bool {
    let crossings = (0..mesh.corners.len())
        .into_par_iter()
        .filter(|&index| ray_crosses(point, &mesh.triangle(index)))
        .count();

    crossings % 2 == 1
}

// The Möller–Trumbore test, which finds where the ray meets the triangle's plane in the triangle's own coordinates.
fn ray_crosses(origin: Vector, triangle: &Triangle) -> bool {
    let first_edge = subtract(triangle[1], triangle[0]);
    let second_edge = subtract(triangle[2], triangle[0]);
    let perpendicular = cross(RAY_DIRECTION, second_edge);
    let determinant = dot(first_edge, perpendicular);

    if determinant.abs() <= f64::EPSILON {
        return false;
    }

    let offset = subtract(origin, triangle[0]);
    let u = dot(offset, perpendicular) / determinant;

    if !(0.0..=1.0).contains(&u) {
        return false;
    }

    let across = cross(offset, first_edge);
    let v = dot(RAY_DIRECTION, across) / determinant;

    v >= 0.0 && u + v <= 1.0 && dot(second_edge, across) / determinant > 0.0
}

fn transformed(matrix: &[f64], point: Vector) -> Vector {
    [0, 1, 2].map(|row| {
        matrix[row * 4] * point[0]
            + matrix[row * 4 + 1] * point[1]
            + matrix[row * 4 + 2] * point[2]
            + matrix[row * 4 + 3]
    })
}

// Each face is split into triangles that stay inside it, so a concave face does not cover
// its own notch. A quad is split along whichever diagonal is inside it, where both triangles
// face the same way. A larger face is split by ear clipping, in the plane it faces most.
pub fn triangulate_into(face: &[usize], positions: &[Vector], triangles: &mut Vec<[usize; 3]>) {
    match *face {
        [first, second, third] => triangles.push([first, second, third]),
        [first, second, third, fourth] => {
            let normal = |triangle: [usize; 3]| {
                let [a, b, c] = triangle.map(|vertex| positions[vertex]);
                cross(subtract(b, a), subtract(c, a))
            };

            if dot(normal([first, second, third]), normal([first, third, fourth])) >= 0.0 {
                triangles.extend([[first, second, third], [first, third, fourth]]);
            } else {
                triangles.extend([[second, third, fourth], [second, fourth, first]]);
            }
        }
        _ => match clip_ears(face, positions, face_normal(face, positions)) {
            Some(clipped) => triangles.extend(clipped),
            None => triangles.extend(fan(face)),
        },
    }
}

// The sum of each edge's contribution, as in Newell's method, which gives a normal for a face that is not flat.
fn face_normal(face: &[usize], positions: &[Vector]) -> Vector {
    face.iter().enumerate().fold([0.0; 3], |normal, (index, &vertex)| {
        let current = positions[vertex];
        let next = positions[face[(index + 1) % face.len()]];

        [
            normal[0] + (current[1] - next[1]) * (current[2] + next[2]),
            normal[1] + (current[2] - next[2]) * (current[0] + next[0]),
            normal[2] + (current[0] - next[0]) * (current[1] + next[1]),
        ]
    })
}

// The face is projected onto the plane across its normal's largest component, then each
// corner whose triangle with its neighbours turns the face's way and holds no other corner is
// cut off. If no corner can be cut off, as on a face that crosses itself, `None` is returned.
fn clip_ears(face: &[usize], positions: &[Vector], normal: Vector) -> Option<Vec<[usize; 3]>> {
    let dropped = (0..3).max_by(|&first, &second| normal[first].abs().total_cmp(&normal[second].abs()))?;
    let (u, v) = match dropped {
        0 => (1, 2),
        1 => (2, 0),
        _ => (0, 1),
    };
    let sign = normal[dropped].signum();
    let point = |vertex: usize| (positions[vertex][u], positions[vertex][v]);
    let turn =
        |a: (f64, f64), b: (f64, f64), c: (f64, f64)| ((b.0 - a.0) * (c.1 - a.1) - (b.1 - a.1) * (c.0 - a.0)) * sign;

    let mut remaining = face.to_vec();
    let mut triangles = Vec::with_capacity(face.len() - 2);

    while remaining.len() > 3 {
        let count = remaining.len();
        let ear = (0..count).find(|&index| {
            let [previous, current, next] = [
                remaining[(index + count - 1) % count],
                remaining[index],
                remaining[(index + 1) % count],
            ];
            let (a, b, c) = (point(previous), point(current), point(next));

            turn(a, b, c) > 0.0
                && remaining.iter().all(|&other| {
                    let p = point(other);
                    [previous, current, next].contains(&other)
                        || turn(a, b, p) < 0.0
                        || turn(b, c, p) < 0.0
                        || turn(c, a, p) < 0.0
                })
        })?;

        triangles.push([
            remaining[(ear + count - 1) % count],
            remaining[ear],
            remaining[(ear + 1) % count],
        ]);
        remaining.remove(ear);
    }

    triangles.push([remaining[0], remaining[1], remaining[2]]);

    Some(triangles)
}

fn fan(face: &[usize]) -> Vec<[usize; 3]> {
    (1..face.len() - 1)
        .map(|index| [face[0], face[index], face[index + 1]])
        .collect()
}

fn edges(triangle: &Triangle) -> [Vector; 3] {
    [0, 1, 2].map(|index| subtract(triangle[(index + 1) % 3], triangle[index]))
}

fn projection(triangle: &Triangle, axis: Vector) -> (f64, f64) {
    triangle
        .iter()
        .map(|&point| dot(point, axis))
        .fold((f64::INFINITY, f64::NEG_INFINITY), |(low, high), value| {
            (low.min(value), high.max(value))
        })
}

fn subtract(a: Vector, b: Vector) -> Vector {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}

fn dot(a: Vector, b: Vector) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

fn cross(a: Vector, b: Vector) -> Vector {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}

fn length(a: Vector) -> f64 {
    dot(a, a).sqrt()
}

fn normalized(a: Vector) -> Option<Vector> {
    let size = length(a);

    (size > f64::EPSILON).then(|| [a[0] / size, a[1] / size, a[2] / size])
}
