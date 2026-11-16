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
use numpy::{PyReadonlyArray1, PyReadonlyArray2};
use pyo3::prelude::*;
use rayon::prelude::*;
use std::collections::HashMap;

mod common;
mod edge;
mod face;
mod general;
mod separate;
mod vertex;

use self::common::{
    MODE_EDGE, MODE_FACE, MODE_VERTEX, MeshConnectivity, PositionKey, encode_edge_key, position_to_grid_key,
};
use self::edge::{
    collect_circularizable_tokens, collect_edge_loop_boundary_tokens, collect_edge_mode_tokens, collect_fill_tokens,
};
use self::face::collect_face_mode_tokens;
use self::general::{
    collect_edge_mark_tokens, collect_element_count_tokens, collect_vertex_overlap_tokens,
    has_dissolvable_selected_edge, has_dissolvable_selected_vertex,
};
use self::separate::{
    collect_non_coincident_pair_tokens, collect_separate_edge_tokens, collect_separate_quad_tokens,
    collect_unmarked_edge_tokens,
};
use self::vertex::collect_vertex_mode_tokens;

// The `set_*` methods copy each array, since the analyser outlives the call. An
// array of shape `[n, k]` is stored flat, with element `[i][j]` at `i * k + j`.
#[pyclass]
pub struct EditMeshAnalyser {
    vertex_positions: Vec<f32>,
    vertex_selection: Vec<u8>,

    edge_vertices: Vec<i32>,
    edge_selection: Vec<u8>,
    edge_seam: Vec<u8>,
    edge_sharp: Vec<u8>,
    edge_crease: Vec<f32>,
    edge_bevel: Vec<f32>,

    // Each face's loops are `loop_offsets[face]` up to `loop_offsets[face + 1]`.
    face_selection: Vec<u8>,
    face_normals: Vec<f32>,
    loop_offsets: Vec<i32>,
    loop_edges: Vec<i32>,
    loop_vertices: Vec<i32>,

    // -1 means there is no active element.
    active_vert_index: i32,
    active_edge_index: i32,
    active_face_index: i32,
    // Non-zero if the active vertex belongs to at least one vertex group.
    active_vert_in_vertex_group: i32,

    mode_flags: i32,
}

impl Default for EditMeshAnalyser {
    fn default() -> Self {
        Self {
            vertex_positions: Vec::new(),
            vertex_selection: Vec::new(),
            edge_vertices: Vec::new(),
            edge_selection: Vec::new(),
            edge_seam: Vec::new(),
            edge_sharp: Vec::new(),
            edge_crease: Vec::new(),
            edge_bevel: Vec::new(),
            face_selection: Vec::new(),
            face_normals: Vec::new(),
            loop_offsets: vec![0],
            loop_edges: Vec::new(),
            loop_vertices: Vec::new(),
            active_vert_index: -1,
            active_edge_index: -1,
            active_face_index: -1,
            active_vert_in_vertex_group: 0,
            mode_flags: 0,
        }
    }
}

#[pymethods]
impl EditMeshAnalyser {
    // The select mode flags that `set_mode` takes.
    #[classattr]
    const MODE_VERTEX: i32 = MODE_VERTEX;
    #[classattr]
    const MODE_EDGE: i32 = MODE_EDGE;
    #[classattr]
    const MODE_FACE: i32 = MODE_FACE;

    #[new]
    fn new() -> Self {
        Self::default()
    }

    fn set_verts(&mut self, co: PyReadonlyArray2<'_, f32>, select: PyReadonlyArray1<'_, u8>) {
        self.vertex_positions = co.as_slice().unwrap().to_vec();
        self.vertex_selection = select.as_slice().unwrap().to_vec();
    }

    fn set_edges(
        &mut self,
        verts: PyReadonlyArray2<'_, i32>,
        select: PyReadonlyArray1<'_, u8>,
        seam: PyReadonlyArray1<'_, u8>,
        sharp: PyReadonlyArray1<'_, u8>,
        crease: PyReadonlyArray1<'_, f32>,
        bevel: PyReadonlyArray1<'_, f32>,
    ) {
        self.edge_vertices = verts.as_slice().unwrap().to_vec();
        self.edge_selection = select.as_slice().unwrap().to_vec();
        self.edge_seam = seam.as_slice().unwrap().to_vec();
        self.edge_sharp = sharp.as_slice().unwrap().to_vec();
        self.edge_crease = crease.as_slice().unwrap().to_vec();
        self.edge_bevel = bevel.as_slice().unwrap().to_vec();
    }

    fn set_faces(
        &mut self,
        select: PyReadonlyArray1<'_, u8>,
        normals: PyReadonlyArray2<'_, f32>,
        loop_offsets: PyReadonlyArray1<'_, i32>,
        loop_edge_indices: PyReadonlyArray1<'_, i32>,
        loop_vert_indices: PyReadonlyArray1<'_, i32>,
    ) {
        self.face_selection = select.as_slice().unwrap().to_vec();
        self.face_normals = normals.as_slice().unwrap().to_vec();
        self.loop_offsets = loop_offsets.as_slice().unwrap().to_vec();
        self.loop_edges = loop_edge_indices.as_slice().unwrap().to_vec();
        self.loop_vertices = loop_vert_indices.as_slice().unwrap().to_vec();
    }

    fn set_active(&mut self, vert_index: i32, edge_index: i32, face_index: i32, vert_in_vertex_group: i32) {
        self.active_vert_index = vert_index;
        self.active_edge_index = edge_index;
        self.active_face_index = face_index;
        self.active_vert_in_vertex_group = vert_in_vertex_group;
    }

    fn set_mode(&mut self, flags: i32) {
        self.mode_flags = flags;
    }

    fn analyse(&self) -> Vec<String> {
        let mut tokens: Vec<String> = Vec::new();

        let vertex_positions = &self.vertex_positions;
        let vertex_selection = &self.vertex_selection;
        let edge_vertices = &self.edge_vertices;
        let edge_selection = &self.edge_selection;
        let edge_seam = &self.edge_seam;
        let edge_sharp = &self.edge_sharp;
        let edge_crease = &self.edge_crease;
        let edge_bevel = &self.edge_bevel;
        let face_selection = &self.face_selection;
        let face_normals = &self.face_normals;
        let loop_offsets = &self.loop_offsets;
        let loop_edges = &self.loop_edges;
        let loop_vertices = &self.loop_vertices;

        let vert_count = (vertex_positions.len() / 3) as i32;
        let edge_count = edge_selection.len() as i32;
        let face_count = face_selection.len() as i32;

        tokens.extend(collect_element_count_tokens(vert_count, edge_count, face_count));

        tokens.extend(collect_vertex_overlap_tokens(
            vertex_positions,
            vertex_selection,
            vert_count,
        ));

        let ((edges_per_vertex, edge_lookup), (vertex_position_map, faces_per_edge)) = rayon::join(
            || {
                rayon::join(
                    || {
                        let mut edges_per_vertex: Vec<Vec<i32>> = vec![Vec::new(); vert_count as usize];
                        for edge_index in 0..edge_count {
                            let vert0 = edge_vertices[edge_index as usize * 2];
                            let vert1 = edge_vertices[edge_index as usize * 2 + 1];
                            if vert0 >= 0 {
                                edges_per_vertex[vert0 as usize].push(edge_index);
                            }
                            if vert1 >= 0 {
                                edges_per_vertex[vert1 as usize].push(edge_index);
                            }
                        }
                        edges_per_vertex
                    },
                    || {
                        let mut edge_lookup: HashMap<u64, i32> = HashMap::with_capacity(edge_count as usize);
                        for edge_index in 0..edge_count {
                            let vert0 = edge_vertices[edge_index as usize * 2];
                            let vert1 = edge_vertices[edge_index as usize * 2 + 1];
                            if vert0 >= 0 && vert1 >= 0 {
                                edge_lookup.insert(encode_edge_key(vert0, vert1), edge_index);
                            }
                        }
                        edge_lookup
                    },
                )
            },
            || {
                rayon::join(
                    || {
                        let mut vertex_position_map: HashMap<PositionKey, i32> =
                            HashMap::with_capacity(vert_count as usize);
                        for vert_index in 0..vert_count {
                            vertex_position_map.insert(
                                position_to_grid_key(
                                    vertex_positions[vert_index as usize * 3],
                                    vertex_positions[vert_index as usize * 3 + 1],
                                    vertex_positions[vert_index as usize * 3 + 2],
                                ),
                                vert_index,
                            );
                        }
                        vertex_position_map
                    },
                    || {
                        let mut faces_per_edge: Vec<Vec<i32>> = vec![Vec::new(); edge_count as usize];
                        for face_index in 0..face_count {
                            for loop_index in loop_offsets[face_index as usize]..loop_offsets[face_index as usize + 1] {
                                faces_per_edge[loop_edges[loop_index as usize] as usize].push(face_index);
                            }
                        }
                        faces_per_edge
                    },
                )
            },
        );

        let selected_vert_count = vertex_selection.par_iter().filter(|&&select| select != 0).count() as i32;
        let selected_edge_count = edge_selection.par_iter().filter(|&&select| select != 0).count() as i32;
        let selected_face_count = face_selection.par_iter().filter(|&&select| select != 0).count() as i32;

        let push_selection_tokens = |tokens: &mut Vec<String>, count: i32| {
            if count == 0 {
                tokens.push(SELECTION_NONE.into());
            } else if count == 1 {
                tokens.push(SELECTION_ANY.into());
                tokens.push(SELECTION_SINGLE.into());
            } else {
                tokens.push(SELECTION_ANY.into());
                tokens.push(SELECTION_MULTIPLE.into());
            }
        };

        let mode_flags = self.mode_flags;

        if mode_flags & MODE_VERTEX != 0 {
            tokens.push(MESH_IS_VERTEX_MODE.into());
            push_selection_tokens(&mut tokens, selected_vert_count);
        }
        if mode_flags & MODE_EDGE != 0 {
            tokens.push(MESH_IS_EDGE_MODE.into());
            push_selection_tokens(&mut tokens, selected_edge_count);
        }
        if mode_flags & MODE_FACE != 0 {
            tokens.push(MESH_IS_FACE_MODE.into());
            push_selection_tokens(&mut tokens, selected_face_count);
        }

        // With more than one select mode, the selection is only all if it is all in every mode.
        let mut all_selected = mode_flags != 0;
        let mut any_active_mode_selected = false;
        if mode_flags & MODE_VERTEX != 0 {
            all_selected = all_selected && vert_count > 0 && selected_vert_count == vert_count;
            any_active_mode_selected = any_active_mode_selected || selected_vert_count > 0;
        }
        if mode_flags & MODE_EDGE != 0 {
            all_selected = all_selected && edge_count > 0 && selected_edge_count == edge_count;
            any_active_mode_selected = any_active_mode_selected || selected_edge_count > 0;
        }
        if mode_flags & MODE_FACE != 0 {
            all_selected = all_selected && face_count > 0 && selected_face_count == face_count;
            any_active_mode_selected = any_active_mode_selected || selected_face_count > 0;
        }
        if all_selected {
            tokens.push(SELECTION_ALL.into());
        } else if any_active_mode_selected {
            tokens.push(SELECTION_SUBSET.into());
        }

        if selected_vert_count > 0 {
            tokens.push(MESH_HAS_SELECTED_VERTICES.into());
        }
        if selected_edge_count > 0 {
            tokens.push(MESH_HAS_SELECTED_EDGES.into());
        }
        if selected_face_count > 0 {
            tokens.push(MESH_HAS_SELECTED_FACES.into());
        }

        tokens.extend(collect_edge_mark_tokens(edge_seam, edge_sharp, edge_crease, edge_bevel));

        if mode_flags & MODE_VERTEX != 0 {
            tokens.extend(collect_vertex_mode_tokens(
                vertex_positions,
                vertex_selection,
                edge_vertices,
                &edges_per_vertex,
                &faces_per_edge,
                selected_vert_count,
                vert_count,
                self.active_vert_index,
                self.active_vert_in_vertex_group,
                &vertex_position_map,
            ));
            tokens.extend(collect_non_coincident_pair_tokens(vertex_positions, vertex_selection));
        }

        if mode_flags & MODE_EDGE != 0 {
            tokens.extend(collect_edge_mode_tokens(
                edge_vertices,
                edge_selection,
                edge_seam,
                edge_sharp,
                edge_crease,
                edge_bevel,
                vertex_positions,
                &edges_per_vertex,
                &faces_per_edge,
                loop_offsets,
                loop_edges,
                face_normals,
                selected_edge_count,
                edge_count,
                self.active_edge_index,
                &vertex_position_map,
                &edge_lookup,
            ));
            tokens.extend(collect_edge_loop_boundary_tokens(
                edge_selection,
                edge_vertices,
                &edges_per_vertex,
                loop_offsets,
                loop_edges,
                edge_count,
            ));
            tokens.extend(collect_separate_edge_tokens(
                vertex_positions,
                edge_vertices,
                edge_selection,
            ));
            tokens.extend(collect_unmarked_edge_tokens(edge_selection, edge_seam, edge_sharp));
        }

        if mode_flags & MODE_FACE != 0 {
            tokens.extend(collect_face_mode_tokens(
                face_selection,
                loop_offsets,
                loop_edges,
                loop_vertices,
                &faces_per_edge,
                vertex_positions,
                &edges_per_vertex,
                selected_face_count,
                face_count,
                self.active_face_index,
                &vertex_position_map,
            ));
            tokens.extend(collect_separate_quad_tokens(
                vertex_positions,
                face_selection,
                loop_offsets,
                loop_vertices,
            ));
        }

        tokens.extend(collect_circularizable_tokens(
            edge_selection,
            edge_vertices,
            &edges_per_vertex,
            vertex_positions,
            loop_offsets,
            loop_edges,
            edge_count,
        ));

        let connectivity = MeshConnectivity {
            edge_vertices,
            edges_per_vertex: &edges_per_vertex,
            faces_per_edge: &faces_per_edge,
            loop_offsets,
            loop_edges,
            edge_count,
            face_count,
        };
        tokens.extend(collect_fill_tokens(
            connectivity,
            edge_selection,
            face_selection,
            mode_flags,
        ));

        if has_dissolvable_selected_vertex(
            vertex_selection,
            vertex_positions,
            edge_vertices,
            &edges_per_vertex,
            vert_count,
        ) || has_dissolvable_selected_edge(edge_selection, &faces_per_edge, face_normals, edge_count)
        {
            tokens.push(MESH_SELECTION_HAS_DISSOLVABLE.into());
        }

        tokens
    }
}
