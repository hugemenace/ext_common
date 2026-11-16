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

// A mesh is planar if no vertex is further from its plane than this share of the mesh's size.
const PLANAR_TOLERANCE: f64 = 1e-4;
// The smallest tolerance, so a mesh whose vertices are all in one place counts as planar.
const MIN_TOLERANCE: f64 = 1e-9;
// The largest cosine between a rectangle's sides at a corner, about 0.06 degrees from a right angle.
const RIGHT_ANGLE_COSINE: f64 = 1e-3;
const MIN_FACE_CORNERS: usize = 3;
// Two vertices overlap if they are closer than 0.1 mm, as in `common.meshes.MERGE_DISTANCE`.
const OVERLAP_DISTANCE: f64 = 0.0001;
// The offsets to the neighbouring cubes that sort after a cube. Each pair
// of neighbouring cubes is compared once, from the cube that sorts first.
const LATER_NEIGHBOURS: [[i64; 3]; 13] = [
    [0, 0, 1],
    [0, 1, -1],
    [0, 1, 0],
    [0, 1, 1],
    [1, -1, -1],
    [1, -1, 0],
    [1, -1, 1],
    [1, 0, -1],
    [1, 0, 0],
    [1, 0, 1],
    [1, 1, -1],
    [1, 1, 0],
    [1, 1, 1],
];

type Vector = [f64; 3];

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct MeshShape {
    pub edge_chains: bool,
    pub surface: bool,
    pub open: bool,
    pub planar: bool,
    pub rectangle: bool,
    pub overlapping: bool,
}

// Each selected mesh is added, and a shape token is only produced if every mesh added
// has that shape. The overlapping vertices token is produced if any mesh added has them.
#[pyclass]
#[derive(Default)]
pub struct MeshShapeAnalyser {
    shapes: Vec<MeshShape>,
}

#[pymethods]
impl MeshShapeAnalyser {
    #[new]
    fn new() -> Self {
        Self::default()
    }

    // `positions` holds three coordinates per vertex and `edges` two vertices per edge.
    // `corner_verts` holds each face corner's vertex, and `corner_edges` the edge from it to
    // the next corner, as Blender's `.corner_vert` and `.corner_edge` attributes give them.
    fn add_mesh(
        &mut self,
        positions: PyReadonlyArray1<'_, f32>,
        edges: PyReadonlyArray1<'_, i32>,
        corner_verts: PyReadonlyArray1<'_, i32>,
        corner_edges: PyReadonlyArray1<'_, i32>,
        face_count: usize,
    ) -> PyResult<()> {
        let mesh = Mesh::new(
            slice(&positions)?,
            slice(&edges)?,
            slice(&corner_verts)?,
            slice(&corner_edges)?,
            face_count,
        )?;
        self.shapes.push(mesh.shape());

        Ok(())
    }

    fn analyse(&self) -> Vec<String> {
        let mut tokens: Vec<String> = Vec::new();

        if self.shapes.is_empty() {
            return tokens;
        }

        let every = |test: fn(&MeshShape) -> bool| self.shapes.iter().all(test);

        if every(|shape| shape.edge_chains) {
            tokens.push(SHAPE_EDGE_CHAINS.into());
        }
        if every(|shape| shape.edge_chains && shape.planar) {
            tokens.push(SHAPE_PLANAR_EDGE_CHAINS.into());
        }
        if every(|shape| shape.surface && shape.planar) {
            tokens.push(SHAPE_PLANAR_SURFACE.into());
        }
        if every(|shape| shape.surface && !shape.planar) {
            tokens.push(SHAPE_NON_PLANAR_SURFACE.into());
        }
        if every(|shape| shape.surface && shape.open) {
            tokens.push(SHAPE_OPEN_SURFACE.into());
        }
        if every(|shape| shape.rectangle) {
            tokens.push(SHAPE_RECTANGLE.into());
        }
        if self.shapes.iter().any(|shape| shape.overlapping) {
            tokens.push(SHAPE_HAS_OVERLAPPING_VERTICES.into());
        }

        tokens
    }
}

fn slice<'a, T: numpy::Element>(array: &'a PyReadonlyArray1<'_, T>) -> PyResult<&'a [T]> {
    array
        .as_slice()
        .map_err(|_| PyValueError::new_err("Each array must be contiguous"))
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Surface {
    Open,
    Closed,
}

pub struct Mesh {
    positions: Vec<Vector>,
    edges: Vec<[usize; 2]>,
    corner_verts: Vec<usize>,
    corner_edges: Vec<usize>,
    face_count: usize,
}

impl Mesh {
    pub fn new(
        positions: &[f32],
        edges: &[i32],
        corner_verts: &[i32],
        corner_edges: &[i32],
        face_count: usize,
    ) -> PyResult<Self> {
        if !positions.len().is_multiple_of(3)
            || !edges.len().is_multiple_of(2)
            || corner_verts.len() != corner_edges.len()
            || corner_verts.len() < face_count * MIN_FACE_CORNERS
            || (face_count == 0) != corner_verts.is_empty()
        {
            return Err(PyValueError::new_err("The arrays' lengths do not describe a mesh"));
        }

        let vertex_count = positions.len() / 3;
        let edge_count = edges.len() / 2;
        let index = |value: i32, count: usize| -> PyResult<usize> {
            usize::try_from(value)
                .ok()
                .filter(|&index| index < count)
                .ok_or_else(|| PyValueError::new_err(format!("Index {value} is out of range")))
        };
        let indices = |values: &[i32], count: usize| -> PyResult<Vec<usize>> {
            values.iter().map(|&value| index(value, count)).collect()
        };

        let positions = positions
            .as_chunks::<3>()
            .0
            .iter()
            .map(|&[x, y, z]| [f64::from(x), f64::from(y), f64::from(z)])
            .collect();
        let edges = edges
            .as_chunks::<2>()
            .0
            .iter()
            .map(|&[first, second]| Ok([index(first, vertex_count)?, index(second, vertex_count)?]))
            .collect::<PyResult<_>>()?;

        Ok(Self {
            positions,
            edges,
            corner_verts: indices(corner_verts, vertex_count)?,
            corner_edges: indices(corner_edges, edge_count)?,
            face_count,
        })
    }

    pub fn shape(&self) -> MeshShape {
        let planar = is_planar(&self.positions);
        let surface = self.surface();

        MeshShape {
            edge_chains: self.is_edge_chains(),
            surface: surface.is_some(),
            open: surface == Some(Surface::Open),
            planar,
            rectangle: surface.is_some() && planar && self.is_rectangle(),
            overlapping: has_overlapping_vertices(&self.positions),
        }
    }

    // Edges without faces, where no vertex joins more than two edges, so each chain is a path or a loop.
    fn is_edge_chains(&self) -> bool {
        if self.face_count > 0 || self.edges.is_empty() {
            return false;
        }

        let mut degrees = vec![0u32; self.positions.len()];

        for &[first, second] in &self.edges {
            degrees[first] += 1;
            degrees[second] += 1;
        }

        degrees.iter().all(|&degree| degree <= 2)
    }

    // Faces, where every edge borders one or two of them, so there are no loose
    // edges and no fins. The surface is open if an edge borders only one face.
    fn surface(&self) -> Option<Surface> {
        if self.face_count == 0 {
            return None;
        }

        let mut face_counts = vec![0u32; self.edges.len()];

        for &edge in &self.corner_edges {
            face_counts[edge] += 1;
        }

        if !face_counts.iter().all(|&count| count == 1 || count == 2) {
            return None;
        }

        Some(if face_counts.contains(&1) {
            Surface::Open
        } else {
            Surface::Closed
        })
    }

    // One face with four corners and no other vertices, whose sides meet at right angles.
    // The mesh has one face, so its corners are every corner, in order around the face.
    fn is_rectangle(&self) -> bool {
        if self.face_count != 1 || self.positions.len() != 4 || self.corner_verts.len() != 4 {
            return false;
        }

        let corners: Vec<Vector> = self.corner_verts.iter().map(|&vertex| self.positions[vertex]).collect();

        (0..4).all(|corner| {
            let previous = normalized(subtract(corners[(corner + 3) % 4], corners[corner]));
            let next = normalized(subtract(corners[(corner + 1) % 4], corners[corner]));

            match (previous, next) {
                (Some(previous), Some(next)) => dot(previous, next).abs() <= RIGHT_ANGLE_COSINE,
                _ => false,
            }
        })
    }
}

// Each vertex is sorted into a cube of the overlap distance, so two overlapping vertices are in one cube or in
// neighbouring cubes. Each cube's vertices are compared with each other, then with those of each neighbouring cube.
//
// Adding one offset to every cube's coordinates keeps them in sorted order. So for each offset, one pass through the
// sorted cubes finds each cube's neighbour at that offset, by moving a second position forwards until it reaches it.
pub fn has_overlapping_vertices(positions: &[Vector]) -> bool {
    let cell = |position: Vector| position.map(|value| (value / OVERLAP_DISTANCE).floor() as i64);
    let mut sorted: Vec<([i64; 3], usize)> = positions
        .par_iter()
        .enumerate()
        .map(|(index, &position)| (cell(position), index))
        .collect();
    sorted.par_sort_unstable_by_key(|&(key, _)| key);

    let cubes: Vec<&[([i64; 3], usize)]> = sorted.chunk_by(|first, second| first.0 == second.0).collect();
    let close = |first: &([i64; 3], usize), second: &([i64; 3], usize)| {
        length(subtract(positions[first.1], positions[second.1])) < OVERLAP_DISTANCE
    };
    let any_close = |first: &[([i64; 3], usize)], second: &[([i64; 3], usize)]| {
        first.iter().any(|one| second.iter().any(|other| close(one, other)))
    };

    let within = || {
        cubes.par_iter().any(|cube| {
            cube.iter()
                .enumerate()
                .any(|(index, first)| cube[index + 1..].iter().any(|second| close(first, second)))
        })
    };
    let across = || {
        LATER_NEIGHBOURS.par_iter().any(|offset| {
            let mut neighbour = 0;

            cubes.iter().any(|cube| {
                let target = [0, 1, 2].map(|axis| cube[0].0[axis] + offset[axis]);

                while neighbour < cubes.len() && cubes[neighbour][0].0 < target {
                    neighbour += 1;
                }

                neighbour < cubes.len() && cubes[neighbour][0].0 == target && any_close(cube, cubes[neighbour])
            })
        })
    };

    within() || across()
}

// The plane is set by the first vertex, the vertex furthest from it, and the vertex furthest from the
// line through both. Those three vertices span a wide triangle, so the plane's normal is accurate
// without fitting a plane. If every vertex is on that line, the mesh is straight, and so planar.
pub fn is_planar(positions: &[Vector]) -> bool {
    let Some(&origin) = positions.first() else {
        return true;
    };

    let furthest = |distance: &dyn Fn(Vector) -> f64| {
        positions
            .iter()
            .map(|&position| (distance(position), position))
            .fold(
                (0.0, origin),
                |best, candidate| if candidate.0 > best.0 { candidate } else { best },
            )
    };

    let (size, far) = furthest(&|position| length(subtract(position, origin)));
    let tolerance = (size * PLANAR_TOLERANCE).max(MIN_TOLERANCE);
    let Some(axis) = normalized(subtract(far, origin)) else {
        return true;
    };

    let (offset, wide) = furthest(&|position| length(cross(axis, subtract(position, origin))));

    if offset <= tolerance {
        return true;
    }

    let Some(normal) = normalized(cross(axis, subtract(wide, origin))) else {
        return true;
    };

    positions
        .iter()
        .all(|&position| dot(subtract(position, origin), normal).abs() <= tolerance)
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

    (size > 0.0).then(|| [a[0] / size, a[1] / size, a[2] / size])
}
