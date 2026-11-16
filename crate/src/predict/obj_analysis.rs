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
use pyo3::prelude::*;

// The flag that marks a selected object in the flags that `set_objects` takes.
const FLAG_SELECTED: i32 = 1;

// Names that differ by at most this many edits, once their affixes are stripped, are similar.
const MAX_NAME_DISTANCE: i32 = 3;

fn type_to_token(obj_type: &str) -> Option<&'static str> {
    match obj_type {
        "MESH" => Some(OBJECTS_TARGET_IS_TYPE_MESH),
        "ARMATURE" => Some(OBJECTS_TARGET_IS_TYPE_ARMATURE),
        "CAMERA" => Some(OBJECTS_TARGET_IS_TYPE_CAMERA),
        "CURVE" => Some(OBJECTS_TARGET_IS_TYPE_CURVE),
        "CURVES" => Some(OBJECTS_TARGET_IS_TYPE_CURVES),
        "EMPTY" => Some(OBJECTS_TARGET_IS_TYPE_EMPTY),
        "FONT" => Some(OBJECTS_TARGET_IS_TYPE_FONT),
        "GREASEPENCIL" => Some(OBJECTS_TARGET_IS_TYPE_GREASEPENCIL),
        "LATTICE" => Some(OBJECTS_TARGET_IS_TYPE_LATTICE),
        "LIGHT" => Some(OBJECTS_TARGET_IS_TYPE_LIGHT),
        "LIGHT_PROBE" => Some(OBJECTS_TARGET_IS_TYPE_LIGHT_PROBE),
        "META" => Some(OBJECTS_TARGET_IS_TYPE_META),
        "POINTCLOUD" => Some(OBJECTS_TARGET_IS_TYPE_POINTCLOUD),
        "SPEAKER" => Some(OBJECTS_TARGET_IS_TYPE_SPEAKER),
        "SURFACE" => Some(OBJECTS_TARGET_IS_TYPE_SURFACE),
        "VOLUME" => Some(OBJECTS_TARGET_IS_TYPE_VOLUME),
        _ => None,
    }
}

fn light_type_to_token(light_type: &str) -> Option<&'static str> {
    match light_type {
        "AREA" => Some(OBJECTS_TARGET_IS_TYPE_LIGHT_AREA),
        "POINT" => Some(OBJECTS_TARGET_IS_TYPE_LIGHT_POINT),
        "SPOT" => Some(OBJECTS_TARGET_IS_TYPE_LIGHT_SPOT),
        "SUN" => Some(OBJECTS_TARGET_IS_TYPE_LIGHT_SUN),
        _ => None,
    }
}

// Names such as `L.Arm_high.001` and `R.Arm_high.002` both become `Arm`,
// so that mirrored objects and levels of detail compare as the same name.
pub fn strip_common_affixes_inner(name: &str) -> String {
    let mut name = name.to_string();

    // Blender adds a numeric suffix such as `.001` to the names of copies.
    {
        let bytes = name.as_bytes();
        let mut digits_start = bytes.len();
        while digits_start > 0 && bytes[digits_start - 1].is_ascii_digit() {
            digits_start -= 1;
        }
        if digits_start > 0
            && digits_start < bytes.len()
            && (bytes[digits_start - 1] == b'.' || bytes[digits_start - 1] == b'_')
        {
            name.truncate(digits_start - 1);
        }
    }

    {
        if name.len() >= 2 && name.as_bytes()[1] == b'.' {
            let first_letter = name.as_bytes()[0].to_ascii_uppercase();
            if first_letter == b'L' || first_letter == b'R' {
                name = name[2..].to_string();
            }
        }
        if name.len() >= 2 {
            let last = name.as_bytes()[name.len() - 1].to_ascii_uppercase();
            let second_last = name.as_bytes()[name.len() - 2];
            if (last == b'L' || last == b'R') && (second_last == b'.' || second_last == b'_') {
                let new_length = name.len() - 2;
                name.truncate(new_length);
            }
        }
    }

    {
        for word in ["right", "left", "high", "low"] {
            let word_length = word.len();
            let total = word_length + 1;
            if name.len() < total {
                continue;
            }
            let separator = name.as_bytes()[name.len() - total];
            if separator != b'.' && separator != b'_' {
                continue;
            }
            let tail = &name[name.len() - word_length..];
            if tail.eq_ignore_ascii_case(word) {
                let new_length = name.len() - total;
                name.truncate(new_length);
                break;
            }
        }
    }

    name
}

fn is_side_separator(byte: u8) -> bool {
    matches!(byte, b'.' | b' ' | b'-' | b'_')
}

fn flip_side_letter(byte: u8) -> Option<char> {
    match byte {
        b'l' => Some('r'),
        b'r' => Some('l'),
        b'L' => Some('R'),
        b'R' => Some('L'),
        _ => None,
    }
}

fn find_ignore_case(name: &str, word: &str) -> Option<usize> {
    name.as_bytes()
        .windows(word.len())
        .position(|window| window.eq_ignore_ascii_case(word.as_bytes()))
}

// `object.select_mirror` flips each name with Blender's `BLI_string_flip_side_name`, with the number dropped,
// and selects the object with the flipped name. This follows the same rules. `None` means no side was flipped.
// Blender also drops the number from a name with no side, so `Cube.001` selects `Cube`, which is not a mirror.
pub fn flip_side_name(name: &str) -> Option<String> {
    if name.len() < 3 {
        return None;
    }

    let mut name = name;
    if name.as_bytes().last().is_some_and(u8::is_ascii_digit)
        && let Some(index) = name.rfind('.')
        && name.as_bytes().get(index + 1).is_some_and(u8::is_ascii_digit)
    {
        name = &name[..index];
    }

    let bytes = name.as_bytes();
    let length = bytes.len();

    if length > 1
        && is_side_separator(bytes[length - 2])
        && let Some(side) = flip_side_letter(bytes[length - 1])
    {
        return Some(format!("{}{side}", &name[..length - 1]));
    }
    if length > 1
        && is_side_separator(bytes[1])
        && let Some(side) = flip_side_letter(bytes[0])
    {
        return Some(format!("{side}{}", &name[1..]));
    }

    // Blender only looks at the first match of each word, and only flips it at the start or the end of the
    // name. The flipped word keeps the case of the word it replaces: lower case, upper case or title case.
    if length > 5 {
        for (word, lower, upper, title) in [("right", "left", "LEFT", "Left"), ("left", "right", "RIGHT", "Right")] {
            let Some(index) = find_ignore_case(name, word) else {
                continue;
            };
            if index != 0 && index != length - word.len() {
                continue;
            }

            let found = &bytes[index..];
            let replace = if found[0] == word.as_bytes()[0] {
                lower
            } else if found[1] == word.as_bytes()[1].to_ascii_uppercase() {
                upper
            } else {
                title
            };

            return Some(format!("{}{replace}{}", &name[..index], &name[index + word.len()..]));
        }
    }

    None
}

pub fn levenshtein_distance_inner(first: &str, second: &str) -> i32 {
    let (longer, shorter) = if first.len() >= second.len() {
        (first, second)
    } else {
        (second, first)
    };
    let shorter_length = shorter.len();
    let longer_bytes = longer.as_bytes();
    let shorter_bytes = shorter.as_bytes();

    let mut previous_row: Vec<i32> = (0..=(shorter_length as i32)).collect();
    let mut current_row = vec![0i32; shorter_length + 1];

    for (longer_index, &longer_byte) in longer_bytes.iter().enumerate() {
        current_row[0] = (longer_index + 1) as i32;
        for (shorter_index, &shorter_byte) in shorter_bytes.iter().enumerate() {
            let cost = if longer_byte != shorter_byte { 1 } else { 0 };
            current_row[shorter_index + 1] = (previous_row[shorter_index + 1] + 1)
                .min(current_row[shorter_index] + 1)
                .min(previous_row[shorter_index] + cost);
        }
        std::mem::swap(&mut previous_row, &mut current_row);
    }

    previous_row[shorter_length]
}

// The keys are those of the constraint target operator's `_CONSTRAINT_MAP`.
fn constraint_key_to_token(key: &str) -> Option<&'static str> {
    match key {
        "FOLLOW_TRACK_CAMERA" => Some(OBJECTS_TARGET_HAS_CONSTRAINT_FOLLOW_TRACK_CAMERA),
        "FOLLOW_TRACK_DEPTH_OBJECT" => Some(OBJECTS_TARGET_HAS_CONSTRAINT_FOLLOW_TRACK_DEPTH_OBJECT),
        "OBJECT_SOLVER_CAMERA" => Some(OBJECTS_TARGET_HAS_CONSTRAINT_OBJECT_SOLVER_CAMERA),
        "COPY_LOCATION_TARGET" => Some(OBJECTS_TARGET_HAS_CONSTRAINT_COPY_LOCATION_TARGET),
        "COPY_ROTATION_TARGET" => Some(OBJECTS_TARGET_HAS_CONSTRAINT_COPY_ROTATION_TARGET),
        "COPY_SCALE_TARGET" => Some(OBJECTS_TARGET_HAS_CONSTRAINT_COPY_SCALE_TARGET),
        "COPY_TRANSFORMS_TARGET" => Some(OBJECTS_TARGET_HAS_CONSTRAINT_COPY_TRANSFORMS_TARGET),
        "LIMIT_DISTANCE_TARGET" => Some(OBJECTS_TARGET_HAS_CONSTRAINT_LIMIT_DISTANCE_TARGET),
        "TRANSFORM_TARGET" => Some(OBJECTS_TARGET_HAS_CONSTRAINT_TRANSFORM_TARGET),
        "CLAMP_TO_TARGET" => Some(OBJECTS_TARGET_HAS_CONSTRAINT_CLAMP_TO_TARGET),
        "DAMPED_TRACK_TARGET" => Some(OBJECTS_TARGET_HAS_CONSTRAINT_DAMPED_TRACK_TARGET),
        "LOCKED_TRACK_TARGET" => Some(OBJECTS_TARGET_HAS_CONSTRAINT_LOCKED_TRACK_TARGET),
        "STRETCH_TO_TARGET" => Some(OBJECTS_TARGET_HAS_CONSTRAINT_STRETCH_TO_TARGET),
        "TRACK_TO_TARGET" => Some(OBJECTS_TARGET_HAS_CONSTRAINT_TRACK_TO_TARGET),
        "ACTION_TARGET" => Some(OBJECTS_TARGET_HAS_CONSTRAINT_ACTION_TARGET),
        "CHILD_OF_TARGET" => Some(OBJECTS_TARGET_HAS_CONSTRAINT_CHILD_OF_TARGET),
        "FLOOR_TARGET" => Some(OBJECTS_TARGET_HAS_CONSTRAINT_FLOOR_TARGET),
        "FOLLOW_PATH_TARGET" => Some(OBJECTS_TARGET_HAS_CONSTRAINT_FOLLOW_PATH_TARGET),
        "GEOMETRY_ATTRIBUTE_TARGET" => Some(OBJECTS_TARGET_HAS_CONSTRAINT_GEOMETRY_ATTRIBUTE_TARGET),
        "PIVOT_TARGET" => Some(OBJECTS_TARGET_HAS_CONSTRAINT_PIVOT_TARGET),
        "SHRINKWRAP_TARGET" => Some(OBJECTS_TARGET_HAS_CONSTRAINT_SHRINKWRAP_TARGET),
        _ => None,
    }
}

// The keys are those of the modifier object operator's `_MODIFIER_MAP`.
fn modifier_key_to_token(key: &str) -> Option<&'static str> {
    match key {
        "ARRAY_OFFSET_OBJECT" => Some(OBJECTS_TARGET_HAS_MOD_ARRAY_OFFSET_OBJECT),
        "BOOLEAN_OBJECT" => Some(OBJECTS_TARGET_HAS_MOD_BOOLEAN_OBJECT),
        "CAST_OBJECT" => Some(OBJECTS_TARGET_HAS_MOD_CAST_OBJECT),
        "CURVE_OBJECT" => Some(OBJECTS_TARGET_HAS_MOD_CURVE_OBJECT),
        "HOOK_OBJECT" => Some(OBJECTS_TARGET_HAS_MOD_HOOK_OBJECT),
        "LATTICE_OBJECT" => Some(OBJECTS_TARGET_HAS_MOD_LATTICE_OBJECT),
        "MESH_DEFORM_OBJECT" => Some(OBJECTS_TARGET_HAS_MOD_MESH_DEFORM_OBJECT),
        "MIRROR_OBJECT" => Some(OBJECTS_TARGET_HAS_MOD_MIRROR_OBJECT),
        "NORMAL_EDIT_TARGET" => Some(OBJECTS_TARGET_HAS_MOD_NORMAL_EDIT_TARGET),
        "SCREW_AXIS_OBJECT" => Some(OBJECTS_TARGET_HAS_MOD_SCREW_AXIS_OBJECT),
        "SHRINKWRAP_TARGET" => Some(OBJECTS_TARGET_HAS_MOD_SHRINKWRAP_TARGET),
        "SIMPLE_DEFORM_ORIGIN" => Some(OBJECTS_TARGET_HAS_MOD_SIMPLE_DEFORM_ORIGIN),
        "SURFACE_DEFORM_TARGET" => Some(OBJECTS_TARGET_HAS_MOD_SURFACE_DEFORM_TARGET),
        "VOLUME_TO_MESH_OBJECT" => Some(OBJECTS_TARGET_HAS_MOD_VOLUME_TO_MESH_OBJECT),
        "WARP_FROM_OBJECT" => Some(OBJECTS_TARGET_HAS_MOD_WARP_FROM_OBJECT),
        "WARP_TO_OBJECT" => Some(OBJECTS_TARGET_HAS_MOD_WARP_TO_OBJECT),
        "WAVE_START_OBJECT" => Some(OBJECTS_TARGET_HAS_MOD_WAVE_START_OBJECT),
        _ => None,
    }
}

// `substring` must be lowercase.
fn contains_lowercase(name: &str, substring: &str) -> bool {
    let name_bytes = name.as_bytes();
    let substring_bytes = substring.as_bytes();
    if name_bytes.len() < substring_bytes.len() {
        return false;
    }

    for start in 0..=(name_bytes.len() - substring_bytes.len()) {
        let mut matched = true;
        for offset in 0..substring_bytes.len() {
            if name_bytes[start + offset].to_ascii_lowercase() != substring_bytes[offset] {
                matched = false;
                break;
            }
        }
        if matched {
            return true;
        }
    }

    false
}

#[pyfunction]
pub fn strip_common_affixes(name: String) -> String {
    strip_common_affixes_inner(&name)
}

#[pyfunction]
pub fn levenshtein_distance(first: String, second: String) -> i32 {
    levenshtein_distance_inner(&first, &second)
}

// `set_objects` copies each array, since the analyser outlives the call.
#[pyclass]
pub struct ObjectAnalyser {
    obj_names: Vec<String>,
    obj_types: Vec<String>,
    obj_flags: Vec<i32>,
    obj_dimensions_x: Vec<f32>,
    obj_dimensions_y: Vec<f32>,
    obj_dimensions_z: Vec<f32>,
    obj_has_materials: Vec<i32>,
    obj_has_modifiers: Vec<i32>,

    has_active_camera: bool,
    active_index: i32,

    active_light_type: String,
    active_has_materials: bool,
    active_data_users: i32,
    active_dimension_x: f32,
    active_dimension_y: f32,
    active_dimension_z: f32,

    active_children_count: i32,
    active_children_have_children: bool,
    active_has_parent: bool,
    active_parent_has_parent: bool,
    active_sibling_count: i32,

    active_location_x: f32,
    active_location_y: f32,
    active_location_z: f32,

    active_rotation_mode: String,
    active_rotation_w: f32,
    active_rotation_x: f32,
    active_rotation_y: f32,
    active_rotation_z: f32,

    active_scale_x: f32,
    active_scale_y: f32,
    active_scale_z: f32,

    active_in_collection: bool,
    active_constraint_keys: Vec<String>,
    active_modifier_keys: Vec<String>,
}

impl Default for ObjectAnalyser {
    fn default() -> Self {
        Self {
            obj_names: Vec::new(),
            obj_types: Vec::new(),
            obj_flags: Vec::new(),
            obj_dimensions_x: Vec::new(),
            obj_dimensions_y: Vec::new(),
            obj_dimensions_z: Vec::new(),
            obj_has_materials: Vec::new(),
            obj_has_modifiers: Vec::new(),

            has_active_camera: false,
            active_index: -1,

            active_light_type: String::new(),
            active_has_materials: false,
            active_data_users: 1,
            active_dimension_x: 0.0,
            active_dimension_y: 0.0,
            active_dimension_z: 0.0,

            active_children_count: 0,
            active_children_have_children: false,
            active_has_parent: false,
            active_parent_has_parent: false,
            active_sibling_count: 0,

            active_location_x: 0.0,
            active_location_y: 0.0,
            active_location_z: 0.0,

            active_rotation_mode: "XYZ".to_string(),
            active_rotation_w: 0.0,
            active_rotation_x: 0.0,
            active_rotation_y: 0.0,
            active_rotation_z: 0.0,

            active_scale_x: 1.0,
            active_scale_y: 1.0,
            active_scale_z: 1.0,

            active_in_collection: false,
            active_constraint_keys: Vec::new(),
            active_modifier_keys: Vec::new(),
        }
    }
}

#[pymethods]
impl ObjectAnalyser {
    #[classattr]
    const FLAG_SELECTED: i32 = FLAG_SELECTED;

    #[new]
    fn new() -> Self {
        Self::default()
    }

    #[allow(clippy::too_many_arguments)]
    fn set_objects(
        &mut self,
        names: Vec<String>,
        types: Vec<String>,
        flags: PyReadonlyArray1<'_, i32>,
        dimensions_x: PyReadonlyArray1<'_, f32>,
        dimensions_y: PyReadonlyArray1<'_, f32>,
        dimensions_z: PyReadonlyArray1<'_, f32>,
        has_materials: PyReadonlyArray1<'_, i32>,
        has_modifiers: PyReadonlyArray1<'_, i32>,
    ) {
        self.obj_names = names;
        self.obj_types = types;
        self.obj_flags = flags.as_slice().unwrap().to_vec();
        self.obj_dimensions_x = dimensions_x.as_slice().unwrap().to_vec();
        self.obj_dimensions_y = dimensions_y.as_slice().unwrap().to_vec();
        self.obj_dimensions_z = dimensions_z.as_slice().unwrap().to_vec();
        self.obj_has_materials = has_materials.as_slice().unwrap().to_vec();
        self.obj_has_modifiers = has_modifiers.as_slice().unwrap().to_vec();
    }

    fn set_scene(&mut self, has_active_camera: bool) {
        self.has_active_camera = has_active_camera;
    }

    fn set_active_index(&mut self, index: i32) {
        self.active_index = index;
    }

    fn set_active_data(
        &mut self,
        light_type: String,
        has_materials: bool,
        data_users: i32,
        dimension_x: f32,
        dimension_y: f32,
        dimension_z: f32,
    ) {
        self.active_light_type = light_type;
        self.active_has_materials = has_materials;
        self.active_data_users = data_users;
        self.active_dimension_x = dimension_x;
        self.active_dimension_y = dimension_y;
        self.active_dimension_z = dimension_z;
    }

    fn set_active_hierarchy(
        &mut self,
        children: i32,
        children_have_children: bool,
        has_parent: bool,
        parent_has_parent: bool,
        sibling_count: i32,
    ) {
        self.active_children_count = children;
        self.active_children_have_children = children_have_children;
        self.active_has_parent = has_parent;
        self.active_parent_has_parent = parent_has_parent;
        self.active_sibling_count = sibling_count;
    }

    fn set_active_location(&mut self, x: f32, y: f32, z: f32) {
        self.active_location_x = x;
        self.active_location_y = y;
        self.active_location_z = z;
    }

    fn set_active_rotation(&mut self, mode: String, w: f32, x: f32, y: f32, z: f32) {
        self.active_rotation_mode = mode;
        self.active_rotation_w = w;
        self.active_rotation_x = x;
        self.active_rotation_y = y;
        self.active_rotation_z = z;
    }

    fn set_active_scale(&mut self, x: f32, y: f32, z: f32) {
        self.active_scale_x = x;
        self.active_scale_y = y;
        self.active_scale_z = z;
    }

    fn set_active_collection(&mut self, in_collection: bool) {
        self.active_in_collection = in_collection;
    }

    fn set_active_constraints(&mut self, keys: Vec<String>) {
        self.active_constraint_keys = keys;
    }

    fn set_active_modifiers(&mut self, keys: Vec<String>) {
        self.active_modifier_keys = keys;
    }

    fn analyse(&self) -> Vec<String> {
        let mut tokens: Vec<String> = Vec::new();
        let object_count = self.obj_names.len();
        let active_index = self.active_index;

        let mut selected_count: i32 = 0;
        let mut has_cameras = false;
        let mut has_lights = false;
        let mut has_high_low_lods = false;
        let mut selection_has_modifiers = false;
        let mut scene_has_obj_dimensions = false;
        let mut scene_has_obj_volumes = false;
        let mut scene_has_obj_materials = false;

        for obj_index in 0..object_count {
            if self.obj_flags[obj_index] & FLAG_SELECTED != 0 {
                selected_count += 1;
                if self.obj_has_modifiers[obj_index] != 0 {
                    selection_has_modifiers = true;
                }
            }
            if self.obj_types[obj_index] == "CAMERA" {
                has_cameras = true;
            }
            if self.obj_types[obj_index] == "LIGHT" {
                has_lights = true;
            }
            // Levels of detail are only looked for if there is no active object.
            if active_index < 0
                && !has_high_low_lods
                && (contains_lowercase(&self.obj_names[obj_index], "_high")
                    || contains_lowercase(&self.obj_names[obj_index], "_low"))
            {
                has_high_low_lods = true;
            }
        }

        if object_count == 1 {
            tokens.push(OBJECTS_HAS_SINGLE_OBJECT.into());
        }
        if object_count > 1 {
            tokens.push(OBJECTS_HAS_MULTIPLE_OBJECTS.into());
        }

        if object_count > 0 && selected_count == 0 {
            tokens.push(SELECTION_NONE.into());
        }
        if selected_count == 1 {
            tokens.push(SELECTION_ANY.into());
            tokens.push(SELECTION_SINGLE.into());
        }
        if selected_count > 1 {
            tokens.push(SELECTION_ANY.into());
            tokens.push(SELECTION_MULTIPLE.into());
        }
        if selected_count == 2 {
            tokens.push(SELECTION_PAIR.into());
        }
        if object_count > 0 && selected_count == object_count as i32 {
            tokens.push(SELECTION_ALL.into());
        } else if selected_count > 0 {
            tokens.push(SELECTION_SUBSET.into());
        }

        if selection_has_modifiers {
            tokens.push(OBJECTS_SELECTION_HAS_MODIFIERS.into());
        }
        if has_cameras {
            tokens.push(SCENE_HAS_CAMERAS.into());
        }
        if self.has_active_camera {
            tokens.push(SCENE_HAS_ACTIVE_CAMERA.into());
        }
        if has_lights {
            tokens.push(SCENE_HAS_LIGHTS.into());
        }
        if active_index < 0 && has_high_low_lods {
            tokens.push(SCENE_HAS_HIGH_LOW_LODS.into());
        }

        if active_index < 0 {
            return tokens;
        }

        let active_object = active_index as usize;
        let active_name = &self.obj_names[active_object];
        let active_type = &self.obj_types[active_object];

        // The scene tokens for sizes and materials only count the objects other than the active one.
        for obj_index in 0..object_count {
            if obj_index == active_object {
                continue;
            }
            let x = self.obj_dimensions_x[obj_index];
            let y = self.obj_dimensions_y[obj_index];
            let z = self.obj_dimensions_z[obj_index];
            if x > 0.0 || y > 0.0 || z > 0.0 {
                scene_has_obj_dimensions = true;
            }
            if x > 0.0 && y > 0.0 && z > 0.0 {
                scene_has_obj_volumes = true;
            }
            if self.obj_has_materials[obj_index] != 0 {
                scene_has_obj_materials = true;
            }
            if scene_has_obj_dimensions && scene_has_obj_volumes && scene_has_obj_materials {
                break;
            }
        }
        if scene_has_obj_dimensions {
            tokens.push(SCENE_HAS_OBJECT_DIMENSIONS.into());
        }
        if scene_has_obj_volumes {
            tokens.push(SCENE_HAS_OBJECT_VOLUMES.into());
        }
        if scene_has_obj_materials {
            tokens.push(SCENE_HAS_OBJECT_MATERIALS.into());
        }

        if let Some(token) = type_to_token(active_type) {
            tokens.push(token.into());
        }
        if active_type == "LIGHT"
            && let Some(token) = light_type_to_token(&self.active_light_type)
        {
            tokens.push(token.into());
        }

        if self.active_has_materials {
            tokens.push(OBJECTS_TARGET_HAS_MATERIALS.into());
        }
        if self.active_data_users > 1 {
            tokens.push(OBJECTS_TARGET_HAS_SHARED_DATA.into());
        }
        if self.active_dimension_x > 0.0 || self.active_dimension_y > 0.0 || self.active_dimension_z > 0.0 {
            tokens.push(OBJECTS_TARGET_HAS_DIMENSIONS.into());
        }
        if self.active_dimension_x > 0.0 && self.active_dimension_y > 0.0 && self.active_dimension_z > 0.0 {
            tokens.push(OBJECTS_TARGET_HAS_VOLUME.into());
        }

        // Select Mirror would select nothing if no object has the flipped name.
        if let Some(flipped) = flip_side_name(active_name)
            && self.obj_names.contains(&flipped)
        {
            tokens.push(OBJECTS_TARGET_HAS_MIRROR_AFFIX.into());
        }
        if contains_lowercase(active_name, "_high") {
            tokens.push(OBJECTS_TARGET_HAS_HIGH_LOD_AFFIX.into());
        }
        if contains_lowercase(active_name, "_low") {
            tokens.push(OBJECTS_TARGET_HAS_LOW_LOD_AFFIX.into());
        }

        if self.active_location_x != 0.0 || self.active_location_y != 0.0 || self.active_location_z != 0.0 {
            tokens.push(OBJECTS_TARGET_HAS_TRANSLATION.into());
        }

        let has_rotation = match self.active_rotation_mode.as_str() {
            "QUATERNION" => {
                self.active_rotation_w != 1.0
                    || self.active_rotation_x != 0.0
                    || self.active_rotation_y != 0.0
                    || self.active_rotation_z != 0.0
            }
            "AXIS_ANGLE" => self.active_rotation_w != 0.0,
            _ => self.active_rotation_x != 0.0 || self.active_rotation_y != 0.0 || self.active_rotation_z != 0.0,
        };
        if has_rotation {
            tokens.push(OBJECTS_TARGET_HAS_ROTATION.into());
        }

        if self.active_scale_x != 1.0 || self.active_scale_y != 1.0 || self.active_scale_z != 1.0 {
            tokens.push(OBJECTS_TARGET_HAS_SCALE.into());
        }

        if self.active_in_collection {
            tokens.push(OBJECTS_TARGET_IN_COLLECTION.into());
        }

        let active_base = strip_common_affixes_inner(active_name);
        for obj_index in 0..object_count {
            if obj_index == active_object {
                continue;
            }
            let other_base = strip_common_affixes_inner(&self.obj_names[obj_index]);
            if other_base == active_base || levenshtein_distance_inner(&other_base, &active_base) <= MAX_NAME_DISTANCE {
                tokens.push(SCENE_HAS_SIMILAR_NAMES_TO_TARGET.into());
                break;
            }
        }

        for key in &self.active_constraint_keys {
            if let Some(token) = constraint_key_to_token(key) {
                tokens.push(token.into());
            }
        }

        for key in &self.active_modifier_keys {
            if let Some(token) = modifier_key_to_token(key) {
                tokens.push(token.into());
            }
        }

        if selected_count > 0 {
            let has_children = self.active_children_count > 0;
            let has_multi_generation_descendants = has_children && self.active_children_have_children;
            let has_siblings = self.active_has_parent && self.active_sibling_count > 1;
            let has_ancestors = self.active_has_parent && self.active_parent_has_parent;

            if has_children {
                tokens.push(HIERARCHY_TARGET_HAS_CHILDREN.into());
            }
            if has_multi_generation_descendants {
                tokens.push(HIERARCHY_TARGET_HAS_DESCENDANTS.into());
            }
            if has_siblings {
                tokens.push(HIERARCHY_TARGET_HAS_SIBLINGS.into());
            }
            if self.active_has_parent {
                tokens.push(HIERARCHY_TARGET_HAS_PARENT.into());
            }
            if has_ancestors {
                tokens.push(HIERARCHY_TARGET_HAS_ANCESTORS.into());
                tokens.push(HIERARCHY_TARGET_HAS_ROOT.into());
            }
            if has_siblings
                || has_ancestors
                || has_multi_generation_descendants
                || (self.active_has_parent && has_children)
            {
                tokens.push(HIERARCHY_TARGET_HAS_FAMILY.into());
            }
        }

        tokens
    }
}
