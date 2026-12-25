use super::Studio;
use rfd::FileDialog;
use serde_json::Value;
use std::{
    fs,
    io::{Read, Write},
    path::{Path, PathBuf},
};
use tauri::Manager;

#[derive(Default)]
pub struct Documents {
    pub pending: Option<PathBuf>,
    candidate: Option<PathBuf>,
    current: Option<PathBuf>,
}

fn matches_ext(path: &Path, ext: &str) -> bool {
    path.extension()
        .is_some_and(|s| s.eq_ignore_ascii_case(ext))
}
pub fn project(path: &Path) -> bool {
    matches_ext(path, "starmap") && path.is_file()
}

#[tauri::command]
pub async fn document_io(
    window: tauri::WebviewWindow,
    action: String,
    args: Value,
) -> Result<Value, String> {
    tauri::async_runtime::spawn_blocking(move || {
        perform(&window, &action, args).map_err(|e| e.to_string())
    })
    .await
    .map_err(|e| e.to_string())?
}

fn perform(
    window: &tauri::WebviewWindow,
    action: &str,
    args: Value,
) -> Result<Value, Box<dyn std::error::Error>> {
    let state = window.state::<Studio>();
    #[cfg(feature = "acceptance")]
    let bench = &state.bench;
    #[cfg(feature = "acceptance")]
    if bench.is_some() && matches!(action, "clear" | "open" | "accept" | "pending" | "export") {
        eprintln!("Studio {action}");
    }
    let dialog = |ext: &str| FileDialog::new().add_filter(ext, &[ext]);
    match action {
        "pending" | "open" => {
            let path = if action == "pending" {
                state.docs.lock().unwrap().pending.take()
            } else {
                #[cfg(feature = "acceptance")]
                if let Some(dir) = bench {
                    Some(dir.join("Saved.starmap"))
                } else {
                    dialog("starmap").pick_file()
                }
                #[cfg(not(feature = "acceptance"))]
                {
                    dialog("starmap").pick_file()
                }
            };
            let Some(path) = path else {
                return Ok(Value::Null);
            };
            if !project(&path) || fs::metadata(&path)?.len() > 1_000_000 {
                return Err("项目文件无效或过大".into());
            }
            let mut data = String::new();
            fs::File::open(&path)?
                .take(1_000_001)
                .read_to_string(&mut data)?;
            if data.len() > 1_000_000 {
                return Err("项目文件过大".into());
            }
            state.docs.lock().unwrap().candidate = Some(path);
            return Ok(Value::String(data));
        }
        "accept" => {
            let mut docs = state.docs.lock().unwrap();
            docs.current = docs.candidate.take();
        }
        "clear" => state.docs.lock().unwrap().current = None,
        "save" | "saveAs" | "export" => {
            let ext = if action == "export" {
                args["format"]
                    .as_str()
                    .filter(|s| matches!(*s, "svg" | "png" | "pdf"))
                    .ok_or("未知格式")?
            } else {
                "starmap"
            };
            let current = state.docs.lock().unwrap().current.clone();
            let path = if action == "save" && current.is_some() {
                current
            } else {
                #[cfg(feature = "acceptance")]
                if let Some(dir) = bench {
                    let stem = if action == "export" {
                        let st = &args["project"]["config"]["studio"];
                        let edition = st["edition"]
                            .as_str()
                            .filter(|e| starmap_core::EDITIONS.contains(e))
                            .ok_or("版式")?;
                        format!(
                            "{edition}{}",
                            if st["palette"] == "pine" { "-pine" } else { "" }
                        )
                    } else {
                        "Saved".to_owned()
                    };
                    Some(dir.join(format!("{stem}.{ext}")))
                } else {
                    choose_save_path(ext, &args)?
                }
                #[cfg(not(feature = "acceptance"))]
                {
                    choose_save_path(ext, &args)?
                }
            };
            let Some(path) = path else {
                return Ok(Value::Bool(false));
            };
            if !matches_ext(&path, ext) {
                return Err(format!("请使用 .{ext} 后缀").into());
            }
            let mut tmp = tempfile::NamedTempFile::new_in(path.parent().ok_or("无效路径")?)?;
            if action == "export" {
                #[cfg(feature = "acceptance")]
                if bench.is_some() {
                    println!("BEGIN {ext}");
                }
                let project = starmap_core::Project::parse(&serde_json::to_vec(&args["project"])?)?;
                let bytes = state.engine.lock().unwrap().export(&project, ext)?;
                tmp.write_all(&bytes)?;
            } else {
                let data = args["data"].as_str().ok_or("项目为空")?;
                if data.len() > 1_000_000 {
                    return Err("项目文件过大".into());
                }
                tmp.write_all(data.as_bytes())?;
            }
            tmp.as_file().sync_all()?;
            tmp.persist(&path)?;
            if action != "export" {
                state.docs.lock().unwrap().current = Some(path);
            }
            #[cfg(feature = "acceptance")]
            if bench.is_some() {
                println!("END {action} {ext}");
            }
        }
        #[cfg(feature = "acceptance")]
        "wait" if bench.is_some() => {
            // Occluded WebKit windows coalesce JS timers into one-second ticks.
            let ms = args["ms"].as_u64().ok_or("ms")?.min(4000);
            std::thread::sleep(std::time::Duration::from_millis(ms));
        }
        #[cfg(feature = "acceptance")]
        "shot" if bench.is_some() => {
            let path = bench.as_ref().unwrap().join("Studio.tiff");
            window.with_webview(move |view| {
                use objc2_app_kit::NSImage;
                use objc2_foundation::NSError;
                use objc2_web_kit::WKWebView;
                // Tauri provides this WKWebView on the main thread. WebKit owns
                // the completion arguments for the duration of the block.
                let callback = block2::RcBlock::new(move |img: *mut NSImage, _: *mut NSError| {
                    if let Some(image) = unsafe { img.as_ref() } {
                        if let Some(tiff) = image.TIFFRepresentation() {
                            fs::write(&path, tiff.to_vec()).unwrap();
                        }
                    }
                });
                unsafe {
                    let web = &*view.inner().cast::<WKWebView>();
                    web.takeSnapshotWithConfiguration_completionHandler(None, &callback);
                }
            })?;
        }
        #[cfg(feature = "acceptance")]
        "row" if bench.is_some() => println!("ROW {}", args["index"]),
        #[cfg(feature = "acceptance")]
        "matrix" if bench.is_some() => println!("MATRIX"),
        #[cfg(feature = "acceptance")]
        "preview" if bench.is_some() => println!("PREVIEW"),
        #[cfg(feature = "acceptance")]
        "saved" if bench.is_some() => {
            let expected = bench.as_ref().unwrap().join("Saved.starmap");
            return Ok(Value::Bool(
                state.docs.lock().unwrap().current.as_ref() == Some(&expected),
            ));
        }
        #[cfg(feature = "acceptance")]
        "done" if bench.is_some() => {
            println!("DONE");
            window.close()?;
        }
        #[cfg(feature = "acceptance")]
        "fail" if bench.is_some() => {
            println!("FAILED {args}");
        }
        _ => return Err("未知操作".into()),
    }
    Ok(Value::Bool(true))
}

fn choose_save_path(
    ext: &str,
    args: &Value,
) -> Result<Option<PathBuf>, Box<dyn std::error::Error>> {
    let name = args["name"].as_str().ok_or("无效文件名")?;
    if Path::new(name).file_name() != Some(name.as_ref()) {
        return Err("无效文件名".into());
    }
    Ok(FileDialog::new()
        .add_filter(ext, &[ext])
        .set_file_name(name)
        .save_file())
}
