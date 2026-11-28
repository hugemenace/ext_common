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

use crate::predict::slice;
use crate::predict::tokens::*;
use numpy::PyReadonlyArray1;
use pyo3::prelude::*;

#[pyclass]
pub struct EditLatticeAnalyzer {
    point_select: Vec<u8>,
    points_u: usize,
    points_v: usize,
    points_w: usize,
}

impl Default for EditLatticeAnalyzer {
    fn default() -> Self {
        Self {
            point_select: Vec::new(),
            points_u: 1,
            points_v: 1,
            points_w: 1,
        }
    }
}

#[pymethods]
impl EditLatticeAnalyzer {
    #[new]
    fn new() -> Self {
        Self::default()
    }

    fn set_points(&mut self, select: PyReadonlyArray1<'_, u8>) -> PyResult<()> {
        self.point_select = slice(&select)?.to_vec();

        Ok(())
    }

    fn set_dimensions(&mut self, u: usize, v: usize, w: usize) {
        self.points_u = u;
        self.points_v = v;
        self.points_w = w;
    }

    fn analyze(&self) -> Vec<String> {
        let mut tokens: Vec<String> = Vec::new();

        let total = self.point_select.len();
        let selected: usize = self.point_select.iter().filter(|&&select| select != 0).count();

        if total > 1 {
            tokens.push(LATTICE_HAS_MULTIPLE_POINTS.into());
        }

        if self.points_u > 1 {
            tokens.push(LATTICE_HAS_DEPTH_U.into());
        }

        if self.points_v > 1 {
            tokens.push(LATTICE_HAS_DEPTH_V.into());
        }

        if self.points_w > 1 {
            tokens.push(LATTICE_HAS_DEPTH_W.into());
        }

        if selected == 0 {
            tokens.push(SELECTION_NONE.into());
        } else {
            tokens.push(SELECTION_ANY.into());

            if selected == 1 {
                tokens.push(SELECTION_SINGLE.into());
            } else {
                tokens.push(SELECTION_MULTIPLE.into());
            }

            if selected == total {
                tokens.push(SELECTION_ALL.into());
            } else {
                tokens.push(SELECTION_SUBSET.into());
            }
        }

        tokens
    }
}
