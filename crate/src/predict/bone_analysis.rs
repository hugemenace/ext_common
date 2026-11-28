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
use std::collections::{HashMap, HashSet};

// The characters that separate a bone name's prefix and suffix, in the order they are tried.
const BONE_AFFIX_SEPARATORS: [u8; 3] = *b"._-";

// Floats cannot be hashed, so bone lengths are compared as whole micrometers.
const LENGTH_KEY_SCALE: f64 = 1e6;

fn bone_length_key(length: f32) -> i64 {
    (length as f64 * LENGTH_KEY_SCALE).round() as i64
}

// Only the first separator in `BONE_AFFIX_SEPARATORS` that the name holds is used. The prefix runs to its first
// occurrence and the suffix from its last, so `upper_arm.L` has the prefix `upper_arm.` and the suffix `.L`.
fn bone_name_affixes(name: &str) -> (String, String) {
    let mut prefix = String::new();
    let mut suffix = String::new();

    for &separator in &BONE_AFFIX_SEPARATORS {
        if let Some(position) = name.bytes().position(|byte| byte == separator) {
            prefix = name[..=position].to_string();
            break;
        }
    }

    for &separator in &BONE_AFFIX_SEPARATORS {
        if let Some(position) = name.bytes().rposition(|byte| byte == separator) {
            suffix = name[position..].to_string();
            break;
        }
    }

    (prefix, suffix)
}

fn lowercase(text: &str) -> String {
    text.to_ascii_lowercase()
}

fn bone_has_mirror_counterpart(name_lower: &str, all_names_lower: &HashSet<String>) -> bool {
    struct MirrorPattern {
        left: &'static str,
        right: &'static str,
    }

    const PATTERNS: &[MirrorPattern] = &[
        MirrorPattern {
            left: ".l",
            right: ".r",
        },
        MirrorPattern {
            left: "_l",
            right: "_r",
        },
        MirrorPattern {
            left: "-l",
            right: "-r",
        },
        MirrorPattern {
            left: ".left",
            right: ".right",
        },
        MirrorPattern {
            left: "_left",
            right: "_right",
        },
        MirrorPattern {
            left: "-left",
            right: "-right",
        },
        MirrorPattern {
            left: "l.",
            right: "r.",
        },
        MirrorPattern {
            left: "l_",
            right: "r_",
        },
        MirrorPattern {
            left: "l-",
            right: "r-",
        },
        MirrorPattern {
            left: "left.",
            right: "right.",
        },
        MirrorPattern {
            left: "left_",
            right: "right_",
        },
        MirrorPattern {
            left: "left-",
            right: "right-",
        },
    ];

    let name_length = name_lower.len();

    for pattern in PATTERNS {
        if name_length >= pattern.left.len() && name_lower.ends_with(pattern.left) {
            let candidate = format!("{}{}", &name_lower[..name_length - pattern.left.len()], pattern.right);
            if all_names_lower.contains(&candidate) {
                return true;
            }
        }
        if name_length >= pattern.right.len() && name_lower.ends_with(pattern.right) {
            let candidate = format!("{}{}", &name_lower[..name_length - pattern.right.len()], pattern.left);
            if all_names_lower.contains(&candidate) {
                return true;
            }
        }
        if name_length >= pattern.left.len() && name_lower.starts_with(pattern.left) {
            let candidate = format!("{}{}", pattern.right, &name_lower[pattern.left.len()..]);
            if all_names_lower.contains(&candidate) {
                return true;
            }
        }
        if name_length >= pattern.right.len() && name_lower.starts_with(pattern.right) {
            let candidate = format!("{}{}", pattern.left, &name_lower[pattern.right.len()..]);
            if all_names_lower.contains(&candidate) {
                return true;
            }
        }
    }

    false
}

// The edit and pose armature analyzers both run this.
fn analyze_bones_inner(
    bone_names: &[String],
    bone_select: &[u8],
    bone_lengths: &[f32],
    bone_parent_indices: &[i32],
    bone_child_count: &[i32],
    bone_colors: &[String],
    bone_shape_ids: &[String],
    bone_collection_keys: &[String],
) -> Vec<String> {
    let mut tokens: Vec<String> = Vec::new();

    let bone_count = bone_names.len();
    if bone_count == 0 {
        return tokens;
    }

    if bone_count == 1 {
        tokens.push(BONES_HAS_SINGLE_BONE.into());
    }
    if bone_count > 1 {
        tokens.push(BONES_HAS_MULTIPLE_BONES.into());
    }

    let has_lengths = bone_lengths.len() == bone_count;

    let bone_select = &bone_select[..bone_count];
    let selected_bone_count = bone_select.iter().filter(|&&select| select != 0).count() as i32;

    if selected_bone_count == 0 {
        tokens.push(SELECTION_NONE.into());
        return tokens;
    } else if selected_bone_count == 1 {
        tokens.push(SELECTION_ANY.into());
        tokens.push(SELECTION_SINGLE.into());
    } else {
        tokens.push(SELECTION_ANY.into());
        tokens.push(SELECTION_MULTIPLE.into());
    }
    if selected_bone_count == bone_count as i32 {
        tokens.push(SELECTION_ALL.into());
    } else {
        tokens.push(SELECTION_SUBSET.into());
    }

    let mut selected_indices: Vec<usize> = Vec::with_capacity(selected_bone_count as usize);
    let mut unselected_indices: Vec<usize> = Vec::with_capacity(bone_count - selected_bone_count as usize);

    for (bone_index, &select) in bone_select.iter().enumerate() {
        if select != 0 {
            selected_indices.push(bone_index);
        } else {
            unselected_indices.push(bone_index);
        }
    }

    let mut has_parent = false;
    let mut has_children = false;
    let mut has_siblings = false;

    for &bone_index in &selected_indices {
        if !has_parent && bone_parent_indices[bone_index] >= 0 {
            has_parent = true;
        }
        if !has_children && bone_child_count[bone_index] > 0 {
            has_children = true;
        }
        // A bone has siblings if its parent has more than one child.
        if !has_siblings
            && bone_parent_indices[bone_index] >= 0
            && bone_child_count[bone_parent_indices[bone_index] as usize] > 1
        {
            has_siblings = true;
        }
        if has_parent && has_children && has_siblings {
            break;
        }
    }

    if has_parent {
        tokens.push(HIERARCHY_SELECTION_HAS_PARENT.into());
    }
    if has_children {
        tokens.push(HIERARCHY_SELECTION_HAS_CHILDREN.into());
    }
    if has_siblings {
        tokens.push(HIERARCHY_SELECTION_HAS_SIBLINGS.into());
    }

    if !unselected_indices.is_empty() {
        let mut prefix_per_bone: Vec<String> = Vec::with_capacity(bone_count);
        let mut suffix_per_bone: Vec<String> = Vec::with_capacity(bone_count);
        for bone_name in bone_names {
            let (prefix, suffix) = bone_name_affixes(bone_name);
            prefix_per_bone.push(prefix);
            suffix_per_bone.push(suffix);
        }

        let mut prefix_counts: HashMap<String, i32> = HashMap::new();
        let mut suffix_counts: HashMap<String, i32> = HashMap::new();
        for bone_index in 0..bone_count {
            if !prefix_per_bone[bone_index].is_empty() {
                *prefix_counts.entry(prefix_per_bone[bone_index].clone()).or_insert(0) += 1;
            }
            if !suffix_per_bone[bone_index].is_empty() {
                *suffix_counts.entry(suffix_per_bone[bone_index].clone()).or_insert(0) += 1;
            }
        }

        let shared_prefixes: HashSet<String> = prefix_counts
            .into_iter()
            .filter(|(_, count)| *count > 1)
            .map(|(prefix, _)| prefix)
            .collect();
        let shared_suffixes: HashSet<String> = suffix_counts
            .into_iter()
            .filter(|(_, count)| *count > 1)
            .map(|(suffix, _)| suffix)
            .collect();

        let mut all_bone_lengths: HashSet<i64> = HashSet::new();
        let mut all_bone_colors: HashSet<String> = HashSet::new();
        let mut all_bone_shapes: HashSet<String> = HashSet::new();
        let mut all_bone_collections: HashSet<String> = HashSet::new();
        for bone_index in 0..bone_count {
            if has_lengths {
                all_bone_lengths.insert(bone_length_key(bone_lengths[bone_index]));
            }
            all_bone_collections.insert(bone_collection_keys[bone_index].clone());
            if !bone_colors[bone_index].is_empty() {
                all_bone_colors.insert(bone_colors[bone_index].clone());
            }
            if !bone_shape_ids[bone_index].is_empty() {
                all_bone_shapes.insert(bone_shape_ids[bone_index].clone());
            }
        }

        let varied_length = has_lengths && all_bone_lengths.len() > 1;
        let varied_color = all_bone_colors.len() > 1;
        let varied_shape = all_bone_shapes.len() > 1;
        let varied_collection = all_bone_collections.len() > 1;

        let mut selected_bone_lengths: HashSet<i64> = HashSet::new();
        let mut selected_bone_prefixes: HashSet<String> = HashSet::new();
        let mut selected_bone_suffixes: HashSet<String> = HashSet::new();
        let mut selected_bone_colors: HashSet<String> = HashSet::new();
        let mut selected_bone_shapes: HashSet<String> = HashSet::new();
        let mut selected_bone_collections: HashSet<String> = HashSet::new();

        for &bone_index in &selected_indices {
            if has_lengths {
                selected_bone_lengths.insert(bone_length_key(bone_lengths[bone_index]));
            }
            selected_bone_collections.insert(bone_collection_keys[bone_index].clone());
            if !prefix_per_bone[bone_index].is_empty() && shared_prefixes.contains(&prefix_per_bone[bone_index]) {
                selected_bone_prefixes.insert(prefix_per_bone[bone_index].clone());
            }
            if !suffix_per_bone[bone_index].is_empty() && shared_suffixes.contains(&suffix_per_bone[bone_index]) {
                selected_bone_suffixes.insert(suffix_per_bone[bone_index].clone());
            }
            if !bone_colors[bone_index].is_empty() {
                selected_bone_colors.insert(bone_colors[bone_index].clone());
            }
            if !bone_shape_ids[bone_index].is_empty() {
                selected_bone_shapes.insert(bone_shape_ids[bone_index].clone());
            }
        }

        let mut found_shared_length = false;
        let mut found_shared_prefix = false;
        let mut found_shared_suffix = false;
        let mut found_shared_collection = false;
        let mut found_shared_color = false;
        let mut found_shared_shape = false;

        for &bone_index in &unselected_indices {
            if !found_shared_length
                && varied_length
                && selected_bone_lengths.contains(&bone_length_key(bone_lengths[bone_index]))
            {
                found_shared_length = true;
            }
            if !found_shared_prefix
                && !selected_bone_prefixes.is_empty()
                && shared_prefixes.contains(&prefix_per_bone[bone_index])
                && selected_bone_prefixes.contains(&prefix_per_bone[bone_index])
            {
                found_shared_prefix = true;
            }
            if !found_shared_suffix
                && !selected_bone_suffixes.is_empty()
                && shared_suffixes.contains(&suffix_per_bone[bone_index])
                && selected_bone_suffixes.contains(&suffix_per_bone[bone_index])
            {
                found_shared_suffix = true;
            }
            if !found_shared_collection
                && varied_collection
                && selected_bone_collections.contains(&bone_collection_keys[bone_index])
            {
                found_shared_collection = true;
            }
            if !found_shared_color
                && varied_color
                && !bone_colors[bone_index].is_empty()
                && selected_bone_colors.contains(&bone_colors[bone_index])
            {
                found_shared_color = true;
            }
            if !found_shared_shape
                && varied_shape
                && !bone_shape_ids[bone_index].is_empty()
                && selected_bone_shapes.contains(&bone_shape_ids[bone_index])
            {
                found_shared_shape = true;
            }
            if found_shared_length
                && found_shared_prefix
                && found_shared_suffix
                && found_shared_collection
                && found_shared_color
                && found_shared_shape
            {
                break;
            }
        }

        if found_shared_length {
            tokens.push(BONES_SELECTION_HAS_SHARED_LENGTHS.into());
        }
        if found_shared_prefix {
            tokens.push(BONES_SELECTION_HAS_SHARED_PREFIXES.into());
        }
        if found_shared_suffix {
            tokens.push(BONES_SELECTION_HAS_SHARED_SUFFIXES.into());
        }
        if found_shared_collection {
            tokens.push(BONES_SELECTION_HAS_SHARED_BONE_COLLECTIONS.into());
        }
        if found_shared_color {
            tokens.push(BONES_SELECTION_HAS_SHARED_COLORS.into());
        }
        if found_shared_shape {
            tokens.push(BONES_SELECTION_HAS_SHARED_SHAPES.into());
        }
    }

    let mut all_names_lower: HashSet<String> = HashSet::with_capacity(bone_count);
    for bone_name in bone_names {
        all_names_lower.insert(lowercase(bone_name));
    }

    for &bone_index in &selected_indices {
        if bone_has_mirror_counterpart(&lowercase(&bone_names[bone_index]), &all_names_lower) {
            tokens.push(BONES_HAS_MIRROR.into());
            break;
        }
    }

    tokens
}

// Both analyzers declare the same bone fields, instead of sharing
// a helper type, so that each class is complete on its own.
#[pyclass]
#[derive(Default)]
pub struct EditArmatureAnalyzer {
    bone_names: Vec<String>,
    bone_select: Vec<u8>,
    bone_lengths: Vec<f32>,
    bone_parent_indices: Vec<i32>,
    bone_child_count: Vec<i32>,
    bone_colors: Vec<String>,
    bone_shape_ids: Vec<String>,
    bone_collection_keys: Vec<String>,
}

#[pymethods]
impl EditArmatureAnalyzer {
    #[new]
    fn new() -> Self {
        Self::default()
    }

    #[allow(clippy::too_many_arguments)]
    fn set_bones(
        &mut self,
        names: Vec<String>,
        select: PyReadonlyArray1<'_, u8>,
        lengths: PyReadonlyArray1<'_, f32>,
        parent_indices: PyReadonlyArray1<'_, i32>,
        child_count: PyReadonlyArray1<'_, i32>,
        colors: Vec<String>,
        shape_ids: Vec<String>,
        collection_keys: Vec<String>,
    ) -> PyResult<()> {
        self.bone_names = names;
        self.bone_select = slice(&select)?.to_vec();
        self.bone_lengths = slice(&lengths)?.to_vec();
        self.bone_parent_indices = slice(&parent_indices)?.to_vec();
        self.bone_child_count = slice(&child_count)?.to_vec();
        self.bone_colors = colors;
        self.bone_shape_ids = shape_ids;
        self.bone_collection_keys = collection_keys;

        Ok(())
    }

    fn analyze(&self) -> Vec<String> {
        analyze_bones_inner(
            &self.bone_names,
            &self.bone_select,
            &self.bone_lengths,
            &self.bone_parent_indices,
            &self.bone_child_count,
            &self.bone_colors,
            &self.bone_shape_ids,
            &self.bone_collection_keys,
        )
    }
}

// The pose analyzer runs the same bone analysis, and adds tokens for the active bone's rotation and scale.
#[pyclass]
pub struct PoseArmatureAnalyzer {
    bone_names: Vec<String>,
    bone_select: Vec<u8>,
    bone_lengths: Vec<f32>,
    bone_parent_indices: Vec<i32>,
    bone_child_count: Vec<i32>,
    bone_colors: Vec<String>,
    bone_shape_ids: Vec<String>,
    bone_collection_keys: Vec<String>,

    active_rotation_mode: String,
    active_rotation_w: f32,
    active_rotation_x: f32,
    active_rotation_y: f32,
    active_rotation_z: f32,
    active_scale_x: f32,
    active_scale_y: f32,
    active_scale_z: f32,
}

impl Default for PoseArmatureAnalyzer {
    fn default() -> Self {
        Self {
            bone_names: Vec::new(),
            bone_select: Vec::new(),
            bone_lengths: Vec::new(),
            bone_parent_indices: Vec::new(),
            bone_child_count: Vec::new(),
            bone_colors: Vec::new(),
            bone_shape_ids: Vec::new(),
            bone_collection_keys: Vec::new(),
            active_rotation_mode: "XYZ".to_string(),
            active_rotation_w: 0.0,
            active_rotation_x: 0.0,
            active_rotation_y: 0.0,
            active_rotation_z: 0.0,
            active_scale_x: 1.0,
            active_scale_y: 1.0,
            active_scale_z: 1.0,
        }
    }
}

#[pymethods]
impl PoseArmatureAnalyzer {
    #[new]
    fn new() -> Self {
        Self::default()
    }

    #[allow(clippy::too_many_arguments)]
    fn set_bones(
        &mut self,
        names: Vec<String>,
        select: PyReadonlyArray1<'_, u8>,
        lengths: PyReadonlyArray1<'_, f32>,
        parent_indices: PyReadonlyArray1<'_, i32>,
        child_count: PyReadonlyArray1<'_, i32>,
        colors: Vec<String>,
        shape_ids: Vec<String>,
        collection_keys: Vec<String>,
    ) -> PyResult<()> {
        self.bone_names = names;
        self.bone_select = slice(&select)?.to_vec();
        self.bone_lengths = slice(&lengths)?.to_vec();
        self.bone_parent_indices = slice(&parent_indices)?.to_vec();
        self.bone_child_count = slice(&child_count)?.to_vec();
        self.bone_colors = colors;
        self.bone_shape_ids = shape_ids;
        self.bone_collection_keys = collection_keys;

        Ok(())
    }

    #[allow(clippy::too_many_arguments)]
    fn set_active_pose(
        &mut self,
        rotation_mode: String,
        rotation_w: f32,
        rotation_x: f32,
        rotation_y: f32,
        rotation_z: f32,
        scale_x: f32,
        scale_y: f32,
        scale_z: f32,
    ) {
        self.active_rotation_mode = rotation_mode;
        self.active_rotation_w = rotation_w;
        self.active_rotation_x = rotation_x;
        self.active_rotation_y = rotation_y;
        self.active_rotation_z = rotation_z;
        self.active_scale_x = scale_x;
        self.active_scale_y = scale_y;
        self.active_scale_z = scale_z;
    }

    fn analyze(&self) -> Vec<String> {
        let mut tokens = analyze_bones_inner(
            &self.bone_names,
            &self.bone_select,
            &self.bone_lengths,
            &self.bone_parent_indices,
            &self.bone_child_count,
            &self.bone_colors,
            &self.bone_shape_ids,
            &self.bone_collection_keys,
        );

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
            tokens.push(BONES_POSE_TARGET_HAS_ROTATION.into());
        }

        if self.active_scale_x != 1.0 || self.active_scale_y != 1.0 || self.active_scale_z != 1.0 {
            tokens.push(BONES_POSE_TARGET_HAS_SCALE.into());
        }

        tokens
    }
}
