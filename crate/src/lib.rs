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

// The analyzers are added to the extension's own native module, so its predictors find them beside its other classes.
pub fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<predict::obj_analysis::ObjectAnalyzer>()?;
    module.add_function(wrap_pyfunction!(predict::obj_analysis::strip_common_affixes, module)?)?;
    module.add_function(wrap_pyfunction!(predict::obj_analysis::levenshtein_distance, module)?)?;
    module.add_class::<predict::mesh_analysis::EditMeshAnalyzer>()?;
    module.add_class::<predict::curve_analysis::EditCurveAnalyzer>()?;
    module.add_class::<predict::bone_analysis::EditArmatureAnalyzer>()?;
    module.add_class::<predict::bone_analysis::PoseArmatureAnalyzer>()?;
    module.add_class::<predict::lattice_analysis::EditLatticeAnalyzer>()?;
    module.add_class::<predict::uv_analysis::EditUvAnalyzer>()?;
    module.add_class::<predict::shape_analysis::MeshShapeAnalyzer>()?;
    module.add_class::<predict::intersection_analysis::MeshIntersectionAnalyzer>()?;

    Ok(())
}
