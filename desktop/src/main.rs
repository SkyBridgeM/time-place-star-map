mod files;
use serde_json::Value;
use std::{
    io::{BufRead, BufReader},
    path::PathBuf,
    process::{Child, Command, Stdio},
    sync::{mpsc, Mutex, OnceLock},
    thread,
    time::Duration,
};
use tauri::{
    ipc::CapabilityBuilder,
    menu::{MenuBuilder, MenuItemBuilder, SubmenuBuilder},
    AppHandle, Manager, RunEvent, WebviewUrl, WebviewWindowBuilder,
};

#[derive(Default)]
struct Studio {
    child: Mutex<Option<Child>>,
    origin: OnceLock<String>,
    token: String,
    docs: Mutex<files::Documents>,
    #[cfg(feature = "acceptance")]
    bench: Option<PathBuf>,
}

impl Studio {
    fn stop(&self) {
        if let Some(mut child) = self.child.lock().unwrap().take() {
            drop(child.stdin.take());
            for _ in 0..50 {
                if matches!(child.try_wait(), Ok(Some(_))) {
                    return;
                }
                thread::sleep(Duration::from_millis(20));
            }
            let _ = child.kill();
            let _ = child.wait();
        }
    }
}

fn client(seconds: u64) -> ureq::Agent {
    ureq::Agent::config_builder()
        .proxy(None)
        .max_redirects(0)
        .timeout_global(Some(Duration::from_secs(seconds)))
        .build()
        .into()
}

#[tauri::command]
fn session_token(state: tauri::State<Studio>) -> String {
    state.token.clone()
}

fn start(app: &AppHandle) -> Result<(), Box<dyn std::error::Error>> {
    let state = app.state::<Studio>();
    let exe = app.path().resource_dir()?.join("StarMap/StarMap");
    let mut child = Command::new(&exe)
        .current_dir(exe.parent().unwrap())
        .args([
            "--host",
            "127.0.0.1",
            "--port",
            "0",
            "--no-browser",
            "--watch-stdin",
        ])
        .env("TPSM_TOKEN", &state.token)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .spawn()?;
    let stdout = child.stdout.take().unwrap();
    #[cfg(feature = "acceptance")]
    let pid = child.id();
    *state.child.lock().unwrap() = Some(child);
    let (send, recv) = mpsc::channel();
    thread::spawn(move || {
        for line in BufReader::new(stdout).lines().map_while(Result::ok) {
            if let Some(info) = line.strip_prefix("READY ") {
                let _ = send.send(info.to_owned());
            }
        }
    });
    let info: Value = serde_json::from_str(&recv.recv_timeout(Duration::from_secs(60))?)?;
    let port = info["port"]
        .as_u64()
        .filter(|x| (1..65536).contains(x))
        .ok_or("invalid port")?;
    if info["host"] != "127.0.0.1" {
        return Err("invalid host".into());
    }
    let origin = format!("http://127.0.0.1:{port}");
    let http = client(3);
    let mut ready = None;
    for _ in 0..100 {
        if state
            .child
            .lock()
            .unwrap()
            .as_mut()
            .ok_or("closed")?
            .try_wait()?
            .is_some()
        {
            return Err("engine stopped".into());
        }
        if let Ok(mut res) = http
            .get(format!("{origin}/studio/api/data-status"))
            .header("Authorization", format!("Bearer {}", state.token))
            .call()
        {
            if res.status() == 200 {
                ready = res.body_mut().read_json::<Value>()?["offline_ready"].as_bool();
                break;
            }
        }
        thread::sleep(Duration::from_millis(50));
    }
    let _offline = ready.ok_or("engine not responding")?;
    #[cfg(feature = "acceptance")]
    if state.bench.is_some() {
        println!("READY {pid} {port} {_offline}");
    }
    state.origin.set(origin.clone()).unwrap();
    app.add_capability(
        CapabilityBuilder::new("engine")
            .local(false)
            .window("main")
            .remote(format!("{origin}/*"))
            .permission("studio"),
    )?;
    app.get_webview_window("main")
        .ok_or("closed")?
        .navigate(origin.parse()?)?;
    // Do not keep a privileged window on a port that another service can reclaim.
    loop {
        thread::sleep(Duration::from_millis(250));
        let mut guard = state.child.lock().unwrap();
        let Some(child) = guard.as_mut() else { break };
        if child.try_wait()?.is_some() {
            drop(guard);
            app.exit(1);
            break;
        }
    }
    Ok(())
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
        .filter(|v| v == "measure" || v == "kill")
        .map(|_| {
            tempfile::Builder::new()
                .prefix("results-")
                .tempdir_in(".")
                .unwrap()
                .keep()
        });
    let state = Studio {
        token: rand::random::<[u8; 32]>()
            .iter()
            .map(|b| format!("{b:02x}"))
            .collect(),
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
        .invoke_handler(tauri::generate_handler![session_token, files::document_io]);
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
    let builder = builder.on_menu_event(|app, event| match event.id().as_ref() {
        action @ ("fresh" | "open" | "save" | "saveAs") => dispatch(app, action),
        _ => (),
    });
    let builder = builder.setup(|app| {
        let handle = app.handle().clone();
        let builder = WebviewWindowBuilder::new(app, "main", WebviewUrl::App("index.html".into()))
            .title("时地星图")
            .inner_size(1280., 840.)
            .incognito(true)
            // Let a pending file operation complete even when the window is covered.
            .background_throttling(tauri::utils::config::BackgroundThrottlingPolicy::Throttle)
            .on_navigation(move |url| match handle.state::<Studio>().origin.get() {
                Some(origin) => url.origin().ascii_serialization() == *origin && url.path() == "/",
                None => url.scheme() == "tauri",
            });
        #[cfg(feature = "acceptance")]
        let builder = builder.on_page_load(|window, page| {
            if page.event() == tauri::webview::PageLoadEvent::Finished
                && page.url().scheme() == "http"
                && window.state::<Studio>().bench.is_some()
            {
                println!("LOADED");
                if std::env::var("TPSM_ACCEPTANCE").as_deref() == Ok("measure") {
                    let _ = window.eval(include_str!("measure.js"));
                }
            }
        });
        builder.build()?;
        let handle = app.handle().clone();
        thread::spawn(move || {
            if let Err(err) = start(&handle) {
                eprintln!("Engine startup failed: {err}");
                handle.state::<Studio>().stop();
                if let Some(w) = handle.get_webview_window("main") {
                    let message = "本地引擎启动失败，请检查安装包并重新启动。";
                    let _ = w.eval(format!(
                        "document.querySelector('p').textContent='{message}'"
                    ));
                }
            }
        });
        Ok(())
    });
    let desktop = builder
        .build(tauri::generate_context!())
        .expect("desktop initialization failed");
    desktop.run(|app, event| match event {
        RunEvent::Opened { urls } => {
            if let Some(path) = urls
                .iter()
                .filter_map(|u| u.to_file_path().ok())
                .find(|p| files::project(p))
            {
                app.state::<Studio>().docs.lock().unwrap().pending = Some(path);
                dispatch(app, "pending");
            }
        }
        RunEvent::Exit => app.state::<Studio>().stop(),
        _ => (),
    });
}
