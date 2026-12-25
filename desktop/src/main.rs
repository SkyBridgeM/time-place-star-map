mod files;
mod online;
use serde_json::Value;
use starmap_core::{Project, StudioEngine};
use std::{path::PathBuf, sync::Mutex};
use tauri::{
    ipc::{CapabilityBuilder, Response},
    menu::{MenuBuilder, MenuItemBuilder, SubmenuBuilder},
    AppHandle, Manager, RunEvent, WebviewUrl, WebviewWindowBuilder,
};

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
    let builder = builder.menu(|app| {
        let app_menu = SubmenuBuilder::new(app, "StarMap")
            .quit_with_text("退出时地星图")
            .build()?;
        let mut menu = SubmenuBuilder::new(app, "文件");
        for (id, label, key) in [
            ("fresh", "新建", "CmdOrCtrl+N"),
            ("open", "打开…", "CmdOrCtrl+O"),
            ("save", "保存", "CmdOrCtrl+S"),
            ("saveAs", "另存为…", "CmdOrCtrl+Shift+S"),
        ] {
            menu = menu.item(
                &MenuItemBuilder::with_id(id, label)
                    .accelerator(key)
                    .build(app)?,
            );
        }
        let edit = SubmenuBuilder::new(app, "编辑")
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
    });
    let builder = builder.on_menu_event(|app, event| {
        if let action @ ("fresh" | "open" | "save" | "saveAs") = event.id().as_ref() {
            dispatch(app, action)
        }
    });
    let builder = builder.setup(|app| {
        app.add_capability(
            CapabilityBuilder::new("studio-local")
                .window("main")
                .permission("studio"),
        )?;
        let builder = WebviewWindowBuilder::new(app, "main", WebviewUrl::App("index.html".into()))
            .title("时地星图")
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
