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

mod common;
mod islands;
mod overlap;
mod similar;
mod traits;

use self::common::{MODE_EDGE, MODE_FACE, MODE_ISLAND, MODE_SYNC, MODE_VERTEX, UvTopology, group_any};
use self::islands::collect_island_tokens;
use self::similar::collect_similar_tokens;
use self::traits::collect_trait_tokens;

// Only the faces shown in the UV Editor are passed in. The UV selection is stored on loops, so the
// loops are grouped into the elements that the UV Editor shows before the selection is counted.
#[pyclass]
#[derive(Default)]
pub struct EditUvAnalyser {
    // One value for each loop, with the UVs and positions stored flat.
    loop_vert_indices: Vec<i32>,
    loop_edge_indices: Vec<i32>,
    loop_uvs: Vec<f32>,
    loop_positions: Vec<f32>,
    loop_vert_selection: Vec<u8>,
    loop_edge_selection: Vec<u8>,
    loop_pins: Vec<u8>,

    // Each face's loops are `face_loop_offsets[face]` up to `face_loop_offsets[face + 1]`.
    face_selection: Vec<u8>,
    face_loop_offsets: Vec<i32>,

    mode_flags: u8,
}

#[pymethods]
impl EditUvAnalyser {
    // The select mode flags that `set_mode` takes.
    #[classattr]
    const MODE_VERTEX: u8 = MODE_VERTEX;
    #[classattr]
    const MODE_EDGE: u8 = MODE_EDGE;
    #[classattr]
    const MODE_FACE: u8 = MODE_FACE;
    #[classattr]
    const MODE_ISLAND: u8 = MODE_ISLAND;
    #[classattr]
    const MODE_SYNC: u8 = MODE_SYNC;

    #[new]
    fn new() -> Self {
        Self::default()
    }

    #[allow(clippy::too_many_arguments)]
    fn set_loops(
        &mut self,
        vert_indices: PyReadonlyArray1<'_, i32>,
        edge_indices: PyReadonlyArray1<'_, i32>,
        uvs: PyReadonlyArray2<'_, f32>,
        positions: PyReadonlyArray2<'_, f32>,
        vert_select: PyReadonlyArray1<'_, u8>,
        edge_select: PyReadonlyArray1<'_, u8>,
        pins: PyReadonlyArray1<'_, u8>,
    ) {
        self.loop_vert_indices = vert_indices.as_slice().unwrap().to_vec();
        self.loop_edge_indices = edge_indices.as_slice().unwrap().to_vec();
        self.loop_uvs = uvs.as_slice().unwrap().to_vec();
        self.loop_positions = positions.as_slice().unwrap().to_vec();
        self.loop_vert_selection = vert_select.as_slice().unwrap().to_vec();
        self.loop_edge_selection = edge_select.as_slice().unwrap().to_vec();
        self.loop_pins = pins.as_slice().unwrap().to_vec();
    }

    fn set_faces(&mut self, select: PyReadonlyArray1<'_, u8>, loop_offsets: PyReadonlyArray1<'_, i32>) {
        self.face_selection = select.as_slice().unwrap().to_vec();
        self.face_loop_offsets = loop_offsets.as_slice().unwrap().to_vec();
    }

    fn set_mode(&mut self, flags: u8) {
        self.mode_flags = flags;
    }

    fn analyse(&self) -> Vec<String> {
        let mut tokens: Vec<String> = Vec::new();

        let mode = self.mode_flags & !MODE_SYNC;
        let sync = self.mode_flags & MODE_SYNC != 0;

        tokens.push(
            match mode {
                MODE_VERTEX => UV_IS_VERTEX_MODE,
                MODE_EDGE => UV_IS_EDGE_MODE,
                MODE_FACE => UV_IS_FACE_MODE,
                _ => UV_IS_ISLAND_MODE,
            }
            .into(),
        );

        let topology = UvTopology::build(
            &self.loop_vert_indices,
            &self.loop_edge_indices,
            &self.loop_uvs,
            &self.face_loop_offsets,
        );

        let uv_vertex_selected = group_any(
            &topology.loop_uv_vertex,
            topology.uv_vertex_count,
            &self.loop_vert_selection,
        );
        let uv_edge_selected = group_any(
            &topology.loop_uv_edge,
            topology.uv_edge_count,
            &self.loop_edge_selection,
        );
        let face_selected: Vec<bool> = self.face_selection.iter().map(|&select| select != 0).collect();
        let island_selected = group_any(&topology.face_island, topology.island_count, &self.face_selection);

        // The elements of the current select mode and the island each belongs to.
        let (element_selected, element_island) = match mode {
            MODE_VERTEX => (
                &uv_vertex_selected,
                element_islands(&topology.loop_uv_vertex, topology.uv_vertex_count, &topology),
            ),
            MODE_EDGE => (
                &uv_edge_selected,
                element_islands(&topology.loop_uv_edge, topology.uv_edge_count, &topology),
            ),
            MODE_FACE => (&face_selected, topology.face_island.clone()),
            _ => (&island_selected, (0..topology.island_count).collect()),
        };

        tokens.extend(collect_selection_tokens(element_selected));

        tokens.extend(collect_island_tokens(
            &topology,
            mode,
            sync,
            element_selected,
            &element_island,
            &self.loop_vert_selection,
        ));

        tokens.extend(collect_similar_tokens(
            &topology,
            mode,
            &self.loop_uvs,
            &self.loop_positions,
            &self.face_loop_offsets,
            &uv_edge_selected,
            &face_selected,
            &island_selected,
        ));

        tokens.extend(collect_trait_tokens(
            &topology,
            mode,
            &self.loop_uvs,
            &self.loop_pins,
            &self.face_loop_offsets,
            &uv_vertex_selected,
            &uv_edge_selected,
        ));

        tokens
    }
}

// The island of each UV vertex or edge, taken from the face of any of its loops.
fn element_islands(loop_element: &[usize], element_count: usize, topology: &UvTopology) -> Vec<usize> {
    let mut islands = vec![0; element_count];
    for (loop_index, &element) in loop_element.iter().enumerate() {
        islands[element] = topology.face_island[topology.loop_face[loop_index]];
    }

    islands
}

fn collect_selection_tokens(element_selected: &[bool]) -> Vec<String> {
    let mut tokens: Vec<String> = Vec::new();

    let total = element_selected.len();
    let selected = element_selected.iter().filter(|&&select| select).count();

    if selected == 0 {
        tokens.push(SELECTION_NONE.into());
        return tokens;
    }

    tokens.push(SELECTION_ANY.into());
    tokens.push(
        if selected == 1 {
            SELECTION_SINGLE
        } else {
            SELECTION_MULTIPLE
        }
        .into(),
    );
    tokens.push(
        if selected == total {
            SELECTION_ALL
        } else {
            SELECTION_SUBSET
        }
        .into(),
    );

    tokens
}
