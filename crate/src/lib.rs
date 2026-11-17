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

pub mod predict;
pub mod quad_loop;

use pyo3::prelude::*;

// The analysers are added to the extension's own native module, so its predictors find them beside its other classes.
pub fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<predict::obj_analysis::ObjectAnalyser>()?;
    module.add_function(wrap_pyfunction!(predict::obj_analysis::strip_common_affixes, module)?)?;
    module.add_function(wrap_pyfunction!(predict::obj_analysis::levenshtein_distance, module)?)?;
    module.add_class::<predict::mesh_analysis::EditMeshAnalyser>()?;
    module.add_class::<predict::curve_analysis::EditCurveAnalyser>()?;
    module.add_class::<predict::bone_analysis::EditArmatureAnalyser>()?;
    module.add_class::<predict::bone_analysis::PoseArmatureAnalyser>()?;
    module.add_class::<predict::lattice_analysis::EditLatticeAnalyser>()?;
    module.add_class::<predict::uv_analysis::EditUvAnalyser>()?;
    module.add_class::<predict::shape_analysis::MeshShapeAnalyser>()?;
    module.add_class::<predict::intersection_analysis::MeshIntersectionAnalyser>()?;

    Ok(())
}
