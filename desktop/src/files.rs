use super::{client, Studio};
use rfd::FileDialog;
use serde_json::{json, Value};
use std::{
    fs,
    io::{self, Write},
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
            let data = fs::read_to_string(&path)?;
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
                    Some(dir.join(format!("Saved.{ext}")))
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
                let origin = state.origin.get().ok_or("引擎未就绪")?;
                let mut response = client(300)
                    .post(format!("{origin}/studio/api/export"))
                    .header("Authorization", format!("Bearer {}", state.token))
                    .send_json(json!({"format":ext,"project":args["project"]}))?;
                if response.status() != 200 {
                    return Err("导出失败".into());
                }
                let length = response
                    .headers()
                    .get("Content-Length")
                    .ok_or("缺少文件长度")?
                    .to_str()?
                    .parse::<u64>()?;
                if io::copy(&mut response.body_mut().as_reader(), tmp.as_file_mut())? != length
                    || length == 0
                {
                    return Err("导出文件不完整".into());
                }
            } else {
                tmp.write_all(args["data"].as_str().ok_or("项目为空")?.as_bytes())?;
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
            println!("FAILED");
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
