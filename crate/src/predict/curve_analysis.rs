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

// Radii, weights and tilts closer than this are the same, so that floating-point error does not make them vary.
const PROPERTY_TOLERANCE: f32 = 1e-6;
// The default threshold of Blender's `curve.select_similar`.
const DIRECTION_THRESHOLD: f32 = 0.1;
// Blender's `normalize_v3` sets a vector to zero if its squared length is no more than this.
const MIN_NORMALIZE_LENGTH_SQUARED: f32 = 1e-35;

type Vector3 = [f32; 3];

// A curve can hold splines of several types. A Bezier point has a selection for
// its control point and for each handle, and any other point has one selection.
#[pyclass]
pub struct EditCurveAnalyser {
    spline_types: Vec<String>,

    // One value for each Bezier point.
    bezier_control_point_select: Vec<u8>,
    bezier_left_handle_select: Vec<u8>,
    bezier_right_handle_select: Vec<u8>,
    // A point's two handle types as one code, its left type times the number of types plus its right type.
    handle_encodings: Vec<i32>,

    // One value for each point that is not a Bezier point.
    nurb_poly_select: Vec<u8>,

    // One value for each point of every spline, in spline order.
    radii: Vec<f32>,
    weights: Vec<f32>,
    tilts: Vec<f32>,

    // Per spline, in the order of `spline_types`
    spline_point_counts: Vec<usize>,
    spline_cyclic: Vec<bool>,

    // Per point across all splines, in spline order. Points that are not Bezier
    // points have no handles, so their handles are zero and are not read.
    positions: Vec<Vector3>,
    left_handles: Vec<Vector3>,
    right_handles: Vec<Vector3>,
    hidden: Vec<u8>,
    // A Bezier point counts as selected for Select Similar Direction only if its left handle is selected.
    reference_selected: Vec<u8>,
    selected: Vec<u8>,

    // The rotation and scale of the object's world matrix, by rows
    object_matrix: [Vector3; 3],
}

impl Default for EditCurveAnalyser {
    fn default() -> Self {
        Self {
            spline_types: Vec::new(),
            bezier_control_point_select: Vec::new(),
            bezier_left_handle_select: Vec::new(),
            bezier_right_handle_select: Vec::new(),
            handle_encodings: Vec::new(),
            nurb_poly_select: Vec::new(),
            radii: Vec::new(),
            weights: Vec::new(),
            tilts: Vec::new(),
            spline_point_counts: Vec::new(),
            spline_cyclic: Vec::new(),
            positions: Vec::new(),
            left_handles: Vec::new(),
            right_handles: Vec::new(),
            hidden: Vec::new(),
            reference_selected: Vec::new(),
            selected: Vec::new(),
            object_matrix: [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
        }
    }
}

#[pymethods]
impl EditCurveAnalyser {
    #[new]
    fn new() -> Self {
        Self::default()
    }

    fn set_spline_types(&mut self, types: Vec<String>) {
        self.spline_types = types;
    }

    fn set_bezier(
        &mut self,
        control_point_selection: PyReadonlyArray1<'_, u8>,
        left_handle_selection: PyReadonlyArray1<'_, u8>,
        right_handle_selection: PyReadonlyArray1<'_, u8>,
        handle_encodings: PyReadonlyArray1<'_, i32>,
    ) -> PyResult<()> {
        self.bezier_control_point_select = slice(&control_point_selection)?.to_vec();
        self.bezier_left_handle_select = slice(&left_handle_selection)?.to_vec();
        self.bezier_right_handle_select = slice(&right_handle_selection)?.to_vec();
        self.handle_encodings = slice(&handle_encodings)?.to_vec();

        Ok(())
    }

    fn set_nurb_poly(&mut self, select: PyReadonlyArray1<'_, u8>) -> PyResult<()> {
        self.nurb_poly_select = slice(&select)?.to_vec();

        Ok(())
    }

    fn set_point_properties(
        &mut self,
        radii: PyReadonlyArray1<'_, f32>,
        weights: PyReadonlyArray1<'_, f32>,
        tilts: PyReadonlyArray1<'_, f32>,
    ) -> PyResult<()> {
        self.radii = slice(&radii)?.to_vec();
        self.weights = slice(&weights)?.to_vec();
        self.tilts = slice(&tilts)?.to_vec();

        Ok(())
    }

    fn set_spline_points(&mut self, point_counts: Vec<usize>, cyclic: Vec<bool>) {
        self.spline_point_counts = point_counts;
        self.spline_cyclic = cyclic;
    }

    fn set_point_geometry(
        &mut self,
        positions: PyReadonlyArray1<'_, f32>,
        left_handles: PyReadonlyArray1<'_, f32>,
        right_handles: PyReadonlyArray1<'_, f32>,
    ) -> PyResult<()> {
        self.positions = vectors(slice(&positions)?);
        self.left_handles = vectors(slice(&left_handles)?);
        self.right_handles = vectors(slice(&right_handles)?);

        Ok(())
    }

    fn set_point_states(
        &mut self,
        hidden: PyReadonlyArray1<'_, u8>,
        reference_selected: PyReadonlyArray1<'_, u8>,
        selected: PyReadonlyArray1<'_, u8>,
    ) -> PyResult<()> {
        self.hidden = slice(&hidden)?.to_vec();
        self.reference_selected = slice(&reference_selected)?.to_vec();
        self.selected = slice(&selected)?.to_vec();

        Ok(())
    }

    fn set_object_matrix(&mut self, matrix: [Vector3; 3]) {
        self.object_matrix = matrix;
    }

    fn analyse(&self) -> Vec<String> {
        let mut tokens: Vec<String> = Vec::new();

        let spline_count = self.spline_types.len();
        let bezier_control_point_selection = &self.bezier_control_point_select;
        let bezier_left_handle_selection = &self.bezier_left_handle_select;
        let bezier_right_handle_selection = &self.bezier_right_handle_select;
        let nurb_poly_selection = &self.nurb_poly_select;
        let radii = &self.radii;
        let weights = &self.weights;
        let tilts = &self.tilts;
        let handle_encodings = &self.handle_encodings;

        let bezier_point_count = bezier_control_point_selection.len();
        let nurb_point_count = nurb_poly_selection.len();
        let total_point_count = radii.len();

        if total_point_count == 1 {
            tokens.push(CURVES_HAS_SINGLE_POINT.into());
        }
        if total_point_count > 1 {
            tokens.push(CURVES_HAS_MULTIPLE_POINTS.into());
        }

        let mut has_bezier = false;
        let mut has_nurbs = false;
        let mut has_poly = false;
        let mut varied_spline_types = false;

        if spline_count > 0 {
            let first_type = &self.spline_types[0];
            for spline_type in &self.spline_types {
                match spline_type.as_str() {
                    "BEZIER" => has_bezier = true,
                    "NURBS" => has_nurbs = true,
                    "POLY" => has_poly = true,
                    _ => {}
                }
                if !varied_spline_types && spline_type != first_type {
                    varied_spline_types = true;
                }
            }
        }

        if has_bezier {
            tokens.push(CURVES_HAS_BEZIER_SPLINE.into());
        }
        if has_nurbs {
            tokens.push(CURVES_HAS_NURBS_SPLINE.into());
        }
        if has_poly {
            tokens.push(CURVES_HAS_POLY_SPLINE.into());
        }

        let mut selected_bezier_unit_count: i32 = 0;
        let mut any_control_point_selected = false;
        let mut any_handle_selected = false;

        for point_index in 0..bezier_point_count {
            if bezier_control_point_selection[point_index] != 0 {
                selected_bezier_unit_count += 1;
                any_control_point_selected = true;
            }
            if bezier_left_handle_selection[point_index] != 0 || bezier_right_handle_selection[point_index] != 0 {
                selected_bezier_unit_count += 1;
                any_handle_selected = true;
            }
        }

        let selected_nurb_point_count = nurb_poly_selection.iter().filter(|&&select| select != 0).count() as i32;
        let any_point_selected = selected_nurb_point_count > 0;

        if any_control_point_selected {
            tokens.push(CURVES_HAS_CONTROL_POINTS_SELECTED.into());
        }
        if any_handle_selected {
            tokens.push(CURVES_HAS_HANDLES_SELECTED.into());
        }
        if any_point_selected {
            tokens.push(CURVES_HAS_POINTS_SELECTED.into());
        }

        let total_selected_count = selected_bezier_unit_count + selected_nurb_point_count;

        if total_selected_count == 0 {
            tokens.push(SELECTION_NONE.into());
        } else if total_selected_count == 1 {
            tokens.push(SELECTION_ANY.into());
            tokens.push(SELECTION_SINGLE.into());
        } else {
            tokens.push(SELECTION_ANY.into());
            tokens.push(SELECTION_MULTIPLE.into());
        }

        // A Bezier point counts as two parts, its control point and its handles, and any other point counts as one.
        let total_selectable_unit_count = 2 * bezier_point_count as i32 + nurb_point_count as i32;
        if total_selectable_unit_count > 0 && total_selected_count == total_selectable_unit_count {
            tokens.push(SELECTION_ALL.into());
        } else if total_selected_count > 0 {
            tokens.push(SELECTION_SUBSET.into());
        }

        if total_point_count > 1 {
            let mut radii_vary = false;
            let mut weights_vary = false;
            let mut tilts_vary = false;
            let first_radius = radii[0];
            let first_weight = weights[0];
            let first_tilt = tilts[0];

            for point_index in 1..total_point_count {
                if !radii_vary && (radii[point_index] - first_radius).abs() > PROPERTY_TOLERANCE {
                    radii_vary = true;
                }
                if !weights_vary && (weights[point_index] - first_weight).abs() > PROPERTY_TOLERANCE {
                    weights_vary = true;
                }
                if !tilts_vary && (tilts[point_index] - first_tilt).abs() > PROPERTY_TOLERANCE {
                    tilts_vary = true;
                }
                if radii_vary && weights_vary && tilts_vary {
                    break;
                }
            }

            if radii_vary {
                tokens.push(CURVES_HAS_VARIED_RADII.into());
            }
            if weights_vary {
                tokens.push(CURVES_HAS_VARIED_WEIGHTS.into());
            }
            if tilts_vary {
                tokens.push(CURVES_HAS_VARIED_TILTS.into());
            }
        }

        if bezier_point_count > 1 {
            let first_handle_encoding = handle_encodings[0];
            if handle_encodings[1..bezier_point_count]
                .iter()
                .any(|&encoding| encoding != first_handle_encoding)
            {
                tokens.push(CURVES_HAS_VARIED_HANDLE_TYPES.into());
            }
        }

        if varied_spline_types {
            tokens.push(CURVES_HAS_VARIED_SPLINE_TYPES.into());
        }

        if self.has_varied_directions() {
            tokens.push(CURVES_HAS_VARIED_DIRECTIONS.into());
        }

        tokens
    }
}

impl EditCurveAnalyser {
    // This follows Blender's `curve.select_similar` with its default settings. Each visible point
    // is compared with the nearest selected direction. Opposite directions count as the same.
    fn has_varied_directions(&self) -> bool {
        let directions = self.directions();
        let references: Vec<Vector3> = (0..directions.len())
            .filter(|&point| self.hidden[point] == 0 && self.reference_selected[point] != 0)
            .map(|point| directions[point])
            .collect();
        let threshold_cos = (DIRECTION_THRESHOLD * std::f32::consts::FRAC_PI_2).cos();

        (0..directions.len())
            .filter(|&point| self.hidden[point] == 0 && self.selected[point] == 0)
            .any(|point| {
                let direction = directions[point];
                let nearest = references
                    .iter()
                    .min_by(|a, b| distance_squared(**a, direction).total_cmp(&distance_squared(**b, direction)));

                match nearest {
                    Some(&nearest) => {
                        let angle = angle_normalized(direction, nearest);

                        (angle.cos().abs() - threshold_cos).abs() > DIRECTION_THRESHOLD
                    }
                    None => true,
                }
            })
    }

    // A point's direction is the one that Blender's `BKE_nurb_bezt_calc_normal` and
    // `BKE_nurb_bpoint_calc_normal` give, in world space. A Bezier point's direction runs
    // through its handles, and any other point's runs through its neighbours on the spline.
    fn directions(&self) -> Vec<Vector3> {
        let mut directions = Vec::with_capacity(self.positions.len());
        let mut start = 0;

        for (spline, &count) in self.spline_point_counts.iter().enumerate() {
            let is_bezier = self.spline_types[spline] == "BEZIER";
            let cyclic = self.spline_cyclic[spline];

            for index in 0..count {
                let point = start + index;
                let position = self.positions[point];
                let local = if is_bezier {
                    let to_point = normalized(subtract(self.left_handles[point], position));
                    let from_point = normalized(subtract(position, self.right_handles[point]));

                    normalized(add(to_point, from_point))
                } else {
                    let previous = if index > 0 {
                        Some(point - 1)
                    } else {
                        cyclic.then_some(start + count - 1)
                    };
                    let next = if index + 1 < count {
                        Some(point + 1)
                    } else {
                        cyclic.then_some(start)
                    };
                    let mut sum = [0.0; 3];
                    if let Some(previous) = previous {
                        sum = add(sum, normalized(subtract(self.positions[previous], position)));
                    }
                    if let Some(next) = next {
                        sum = add(sum, normalized(subtract(position, self.positions[next])));
                    }

                    normalized(sum)
                };

                directions.push(normalized(self.object_matrix.map(|row| dot(row, local))));
            }

            start += count;
        }

        directions
    }
}

fn vectors(values: &[f32]) -> Vec<Vector3> {
    values.as_chunks::<3>().0.to_vec()
}

fn add(a: Vector3, b: Vector3) -> Vector3 {
    [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
}

fn subtract(a: Vector3, b: Vector3) -> Vector3 {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}

fn dot(a: Vector3, b: Vector3) -> f32 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

fn distance_squared(a: Vector3, b: Vector3) -> f32 {
    let offset = subtract(a, b);

    dot(offset, offset)
}

// As in Blender, a vector that holds `NaN` also becomes zero.
fn normalized(vector: Vector3) -> Vector3 {
    let length_squared = dot(vector, vector);
    if length_squared.is_nan() || length_squared <= MIN_NORMALIZE_LENGTH_SQUARED {
        return [0.0; 3];
    }

    let length = length_squared.sqrt();

    vector.map(|value| value / length)
}

// This is Blender's `angle_normalized_v3v3`. It is not `acos` of the dot product, so a zero
// direction is 60° from any unit direction, and 0° from another zero direction, as it is in Blender.
fn angle_normalized(a: Vector3, b: Vector3) -> f32 {
    let half_chord = |vector: Vector3| (dot(vector, vector).sqrt() / 2.0).clamp(-1.0, 1.0).asin();

    if dot(a, b) >= 0.0 {
        2.0 * half_chord(subtract(a, b))
    } else {
        std::f32::consts::PI - 2.0 * half_chord(add(a, b))
    }
}
