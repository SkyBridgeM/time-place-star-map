mod files;
mod online;
use serde_json::Value;
use starmap_core::{Project, StudioEngine};
use std::{fs, path::PathBuf, sync::Mutex};
use tauri::{
    ipc::{CapabilityBuilder, Response},
    menu::{Menu, MenuBuilder, MenuItemBuilder, SubmenuBuilder},
    AppHandle, Manager, RunEvent, WebviewUrl, WebviewWindowBuilder, Wry,
};

fn ui_lang_path() -> PathBuf {
    starmap_core::default_cache().join("ui_lang")
}

fn read_saved_ui_lang() -> Option<&'static str> {
    let raw = fs::read_to_string(ui_lang_path()).ok()?;
    match raw.trim() {
        "en" => Some("en"),
        "zh" => Some("zh"),
        _ => None,
    }
}

fn normalize_ui_lang(lang: &str) -> &'static str {
    if lang.eq_ignore_ascii_case("en") {
        "en"
    } else {
        "zh"
    }
}

fn build_menu(app: &AppHandle, lang: &str) -> tauri::Result<Menu<Wry>> {
    let en = lang == "en";
    let app_menu = SubmenuBuilder::new(app, "StarMap")
        .quit_with_text(if en {
            "Quit StarMap Studio"
        } else {
            "退出时地星图"
        })
        .build()?;
    let mut menu = SubmenuBuilder::new(app, if en { "File" } else { "文件" });
    let items = if en {
        [
            ("fresh", "New", "CmdOrCtrl+N"),
            ("open", "Open…", "CmdOrCtrl+O"),
            ("save", "Save", "CmdOrCtrl+S"),
            ("saveAs", "Save As…", "CmdOrCtrl+Shift+S"),
        ]
    } else {
        [
            ("fresh", "新建", "CmdOrCtrl+N"),
            ("open", "打开…", "CmdOrCtrl+O"),
            ("save", "保存", "CmdOrCtrl+S"),
            ("saveAs", "另存为…", "CmdOrCtrl+Shift+S"),
        ]
    };
    for (id, label, key) in items {
        menu = menu.item(
            &MenuItemBuilder::with_id(id, label)
                .accelerator(key)
                .build(app)?,
        );
    }
    let edit = SubmenuBuilder::new(app, if en { "Edit" } else { "编辑" })
        .undo()
        .redo()
        .separator()
        .cut()
        .copy()
        .paste()
        .select_all()
        .build()?;
    MenuBuilder::new(app)
        .items(&[&app_menu, &menu.build()?, &edit])
        .build()
}

#[derive(Default)]
struct Studio {
    engine: Mutex<StudioEngine>,
    docs: Mutex<files::Documents>,
    downloads: online::Downloads,
    #[cfg(feature = "acceptance")]
    bench: Option<PathBuf>,
}

async fn worker<T: Send + 'static>(
    task: impl FnOnce() -> anyhow::Result<T> + Send + 'static,
) -> Result<T, String> {
    tauri::async_runtime::spawn_blocking(task)
        .await
        .map_err(|e| e.to_string())?
        .map_err(|e| format!("{e:#}"))
}

#[tauri::command]
async fn studio_api(app: AppHandle, operation: String, payload: Value) -> Result<Value, String> {
    if operation == "get-ui-lang" {
        return Ok(read_saved_ui_lang().map(Value::from).unwrap_or(Value::Null));
    }
    if operation == "set-ui-lang" {
        let lang = normalize_ui_lang(payload["lang"].as_str().unwrap_or("zh"));
        if payload["persist"].as_bool() != Some(false) {
            let path = ui_lang_path();
            if let Some(parent) = path.parent() {
                let _ = fs::create_dir_all(parent);
            }
            let _ = fs::write(path, lang);
        }
        let menu = build_menu(&app, lang).map_err(|e| e.to_string())?;
        app.set_menu(menu).map_err(|e| e.to_string())?;
        if let Some(window) = app.get_webview_window("main") {
            let _ = window.set_title(if lang == "en" {
                "StarMap Studio"
            } else {
                "时地星图"
            });
        }
        return Ok(Value::from(lang));
    }
    worker(move || {
        let state = app.state::<Studio>();
        match operation.as_str() {
            "data-status" => Ok(state.downloads.status()),
            "open" => {
                let data = payload["data"].as_str().unwrap_or_default();
                Ok(Project::parse(data.as_bytes())?.config().clone())
            }
            "search" => online::search(&payload),
            _ => anyhow::bail!("未知操作"),
        }
    })
    .await
}

#[tauri::command]
async fn preview(app: AppHandle, mut payload: Value) -> Result<Response, String> {
    worker(move || {
        // LE header length, UTF-8 scene, then concatenated image bytes.
        let state = app.state::<Studio>();
        let mut images = Vec::new();
        payload["quality"] = "preview".into();
        let scene = state
            .engine
            .lock()
            .unwrap()
            .render_with_images(&payload, |mime, bytes| {
                let offset = images.len();
                images.extend_from_slice(bytes);
                serde_json::json!([mime, offset, bytes.len()])
            })?;
        let mut bytes = vec![0; 4];
        serde_json::to_writer(&mut bytes, &scene)?;
        let len = u32::try_from(bytes.len() - 4)?;
        bytes[..4].copy_from_slice(&len.to_le_bytes());
        bytes.append(&mut images);
        Ok(Response::new(bytes))
    })
    .await
}

fn dispatch(app: &AppHandle, action: &str) {
    if let Some(window) = app.get_webview_window("main") {
        let _ = window.eval(format!("window.studioAction?.('{action}')"));
    }
}

fn main() {
    #[cfg(feature = "acceptance")]
    let bench = std::env::var("TPSM_ACCEPTANCE")
        .ok()
        .filter(|v| v == "measure")
        .map(|_| {
            tempfile::Builder::new()
                .prefix("results-")
                .tempdir_in(".")
                .unwrap()
                .keep()
        });
    let state = Studio {
        #[cfg(feature = "acceptance")]
        bench,
        ..Default::default()
    };
    state.docs.lock().unwrap().pending = std::env::args_os()
        .skip(1)
        .map(PathBuf::from)
        .find(|p| files::project(p))
        .and_then(|p| p.canonicalize().ok());
    let builder = tauri::Builder::default()
        .manage(state)
        .invoke_handler(tauri::generate_handler![
            studio_api,
            preview,
            online::prepare,
            files::document_io
        ]);
    let initial_lang = read_saved_ui_lang().unwrap_or("zh");
    let builder = builder.menu(move |app| build_menu(app, initial_lang));
    let builder = builder.on_menu_event(|app, event| {
        if let action @ ("fresh" | "open" | "save" | "saveAs") = event.id().as_ref() {
            dispatch(app, action)
        }
    });
    let builder = builder.setup(move |app| {
        app.add_capability(
            CapabilityBuilder::new("studio-local")
                .window("main")
                .permission("studio"),
        )?;
        let builder = WebviewWindowBuilder::new(app, "main", WebviewUrl::App("index.html".into()))
            .title(if initial_lang == "en" {
                "StarMap Studio"
            } else {
                "时地星图"
            })
            .inner_size(1280., 840.)
            .incognito(true)
            // Let a pending file operation complete even when the window is covered.
            .background_throttling(tauri::utils::config::BackgroundThrottlingPolicy::Throttle)
            .on_navigation(|url| {
                url.scheme() == "tauri"
                    && url.host_str() == Some("localhost")
                    && matches!(url.path(), "/" | "/index.html")
            });
        #[cfg(feature = "acceptance")]
        let builder = builder.on_page_load(|window, page| {
            if page.event() == tauri::webview::PageLoadEvent::Finished
                && page.url().scheme() == "tauri"
                && window.state::<Studio>().bench.is_some()
            {
                println!("LOADED");
                window
                    .eval(include_str!("measure.js"))
                    .expect("start acceptance run");
            }
        });
        builder.build()?;
        Ok(())
    });
    let desktop = builder
        .build(tauri::generate_context!())
        .expect("desktop initialization failed");
    desktop.run(|app, event| {
        if let RunEvent::Opened { urls } = event {
            if let Some(path) = urls
                .iter()
                .filter_map(|u| u.to_file_path().ok())
                .find(|p| files::project(p))
            {
                app.state::<Studio>().docs.lock().unwrap().pending = Some(path);
                dispatch(app, "pending");
            }
        }
    });
}
