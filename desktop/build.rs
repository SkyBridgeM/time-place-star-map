use std::{fs, path::Path};

fn main() -> std::io::Result<()> {
    // Package just the UI. Fonts and plate atlases already live in starmap-core.
    let src = Path::new("../time_place_star_map/studio");
    let out = Path::new("../build/studio-v2");
    fs::create_dir_all(out.join("studio"))?;
    println!("cargo:rerun-if-changed={}", src.display());
    for file in ["studio.js", "renderer.js", "studio.css"] {
        fs::copy(src.join(file), out.join("studio").join(file))?;
    }
    let html = fs::read_to_string(src.join("index.html"))?
        .replace("1.9.0", env!("CARGO_PKG_VERSION"))
        .replace("四版对比", "八版对比");
    fs::write(out.join("index.html"), html)?;
    let design = include_str!("../rust/starmap-core/data/design.json");
    println!("cargo:rerun-if-changed=../rust/starmap-core/data/design.json");
    fs::write(
        out.join("studio/design.js"),
        format!("Object.assign(window,{design});"),
    )?;
    tauri_build::build();
    Ok(())
}
