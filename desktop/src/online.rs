// Only explicit prepare and online search commands may construct a network client.
use crate::{worker, Studio};
use anyhow::{bail, ensure, Context, Result};
use reqwest::blocking::Client;
use serde_json::{json, Value};
use starmap_core::{CacheSpec, DataCache, SPECS};
use std::{
    collections::BTreeMap,
    fs,
    io::{Read, Seek, Write},
    path::{Path, PathBuf},
    sync::{LazyLock, Mutex},
    thread,
    time::{Duration, Instant},
};
use tauri::{ipc::Channel, AppHandle, Manager};
use tempfile::NamedTempFile;

const UA: &str = "StarMapStudio/2.0.0 (+https://github.com/SkyBridgeM/time-place-star-map)";
static SOURCES: LazyLock<BTreeMap<String, Vec<String>>> =
    LazyLock::new(|| serde_json::from_str(include_str!("mirrors.json")).unwrap());

fn client() -> Result<Client> {
    Ok(Client::builder()
        .user_agent(UA)
        .connect_timeout(Duration::from_secs(10))
        .timeout(Duration::from_secs(30))
        .build()?)
}

pub fn search(payload: &Value) -> Result<Value> {
    let q = payload["query"].as_str().context("地名")?.trim();
    ensure!(
        (1..=200).contains(&q.chars().count()),
        "请输入 1–200 字的地名"
    );
    match payload["mode"].as_str() {
        Some("offline") => return Ok(json!(starmap_core::search(q, 5))),
        Some("online") => (),
        _ => bail!("请选择查询方式"),
    }
    static LAST: Mutex<Option<Instant>> = Mutex::new(None);
    let mut last = LAST.lock().unwrap();
    ensure!(
        last.is_none_or(|t| t.elapsed() >= Duration::from_secs(1)),
        "请稍后再查询"
    );
    *last = Some(Instant::now());
    let response = client()?
        .get("https://nominatim.openstreetmap.org/search")
        .query(&[
            ("q", q),
            ("format", "jsonv2"),
            ("limit", "5"),
            ("accept-language", "zh,en"),
        ])
        .timeout(Duration::from_secs(15))
        .send()?
        .error_for_status()?;
    places(response.take(512 * 1024))
}

fn places(input: impl Read) -> Result<Value> {
    let rows: Vec<Value> = serde_json::from_reader(input)?;
    let mut hits = vec![];
    for row in rows.into_iter().take(5) {
        let number = |k: &str| row[k].as_str()?.parse::<f64>().ok();
        if let (Some(lat), Some(lon), Some(name)) =
            (number("lat"), number("lon"), row["display_name"].as_str())
        {
            if lat.abs() <= 90. && lon.abs() <= 180. {
                let zone = starmap_core::civil::resolve_timezone(lat, lon, None).ok();
                hits.push(json!({"display_name":name,"latitude":lat,"longitude":lon,"timezone":zone,"source":"OpenStreetMap"}));
            }
        }
    }
    Ok(hits.into())
}

type Batch = Vec<&'static CacheSpec>;
type Progress<'a> = dyn Fn(&str, u64, Option<u64>) + Sync + 'a;

fn jobs(status: &Value, fonts: bool) -> Vec<Batch> {
    let items = if fonts {
        &status["fonts"]["fonts"]
    } else {
        &status["datasets"]
    };
    let mut work = vec![];
    let mut fandol = vec![];
    for spec in SPECS.iter().filter(|s| {
        items
            .as_array()
            .unwrap()
            .iter()
            .any(|v| v["id"] == s.id && v["state"] != "ready")
    }) {
        if spec.id.starts_with("fandol_") {
            fandol.push(spec)
        } else {
            work.push(vec![spec])
        }
    }
    if !fandol.is_empty() {
        work.push(fandol)
    }
    work
}

#[derive(Default)]
struct Live {
    active: [bool; 2],
    transfers: BTreeMap<String, Value>,
    errors: [Vec<String>; 2],
}

pub struct Downloads {
    root: PathBuf,
    cache: Mutex<DataCache>,
    live: Mutex<Live>,
}
impl Default for Downloads {
    fn default() -> Self {
        Self::new(starmap_core::default_cache())
    }
}
impl Downloads {
    fn new(root: PathBuf) -> Self {
        Self {
            root,
            cache: Mutex::default(),
            live: Mutex::default(),
        }
    }
    pub fn status(&self) -> Value {
        let mut info = self.cache.lock().unwrap().status(&self.root);
        let live = self.live.lock().unwrap();
        for (i, key) in ["data", "fonts"].iter().enumerate() {
            let target = if i == 0 {
                &mut info
            } else {
                &mut info["fonts"]
            };
            target["busy"] = json!(live.active[i]);
            let events: Vec<_> = live
                .transfers
                .values()
                .filter(|v| v["group"] == *key)
                .collect();
            if i == 1 {
                target["transfers"] = json!(events)
            } else if let Some(item) = events.first() {
                target
                    .as_object_mut()
                    .unwrap()
                    .extend(item.as_object().unwrap().clone());
            }
            if !live.errors[i].is_empty() && !live.active[i] {
                let msg = live.errors[i].join("、") + " 下载失败，请检查网络并重试";
                target["error"] = json!(msg);
                target["message"] = json!(msg);
            }
        }
        info
    }
    fn run(&self, fonts: bool, push: impl Fn(Value) + Sync) -> Result<Value> {
        let i = usize::from(fonts);
        let group = if fonts { "fonts" } else { "data" };
        {
            let mut live = self.live.lock().unwrap();
            ensure!(!live.active[i], "正在下载");
            live.active[i] = true;
            live.errors[i].clear();
        }
        let info = self.status();
        let cn = info["mirror_mode"] == "cn";
        let work = Mutex::new(jobs(&info, fonts));
        thread::scope(|pool| {
            for _ in 0..if fonts { 3 } else { 1 } {
                pool.spawn(|| loop {
                    let batch = work.lock().unwrap().pop();
                    let Some(batch) = batch else { break };
                    let label = batch
                        .iter()
                        .map(|s| s.label.as_str())
                        .collect::<Vec<_>>()
                        .join("、");
                    let report = |stage: &str, done: u64, total: Option<u64>| {
                        let verb = match stage {
                            "probing" => "测速选源",
                            "verifying" => "校验",
                            "retry" => "切换镜像",
                            _ => "下载",
                        };
                        let event = json!({
                            "group":group,"label":label,"stage":stage,
                            "message":format!("正在{verb} · {label}"),
                            "downloaded":done,"total":total
                        });
                        self.live
                            .lock()
                            .unwrap()
                            .transfers
                            .insert(label.clone(), event);
                        push(self.status());
                    };
                    let result = download(&self.root, &batch, cn, &report);
                    {
                        let mut live = self.live.lock().unwrap();
                        live.transfers.remove(&label);
                        if let Err(err) = result {
                            eprintln!("{label}: {err:#}");
                            live.errors[i].push(label);
                        }
                    }
                    push(self.status());
                });
            }
        });
        self.live.lock().unwrap().active[i] = false;
        Ok(self.status())
    }
}

#[tauri::command]
pub async fn prepare(
    app: AppHandle,
    fonts: bool,
    progress: Channel<Value>,
) -> Result<Value, String> {
    worker(move || {
        app.state::<Studio>().downloads.run(fonts, |v| {
            let _ = progress.send(v);
        })
    })
    .await
}

fn probe(http: &Client, url: &str, n: u64) -> Result<Duration> {
    let start = Instant::now();
    let count = (n / 2).min(131072);
    let mut res = http
        .get(url)
        .header("Range", format!("bytes=0-{}", count - 1))
        .timeout(Duration::from_secs(6))
        .send()?
        .error_for_status()?;
    let mut buf = vec![0; count as usize];
    res.read_exact(&mut buf[..1])?;
    let latency = start.elapsed();
    res.read_exact(&mut buf[1..])?;
    let transfer = (start.elapsed() - latency).max(latency / 10);
    Ok(latency + transfer.mul_f64(n as f64 / count as f64))
}

fn download(root: &Path, batch: &Batch, cn: bool, progress: &Progress) -> Result<()> {
    let spec = batch[0];
    let archive = spec.id.starts_with("fandol_");
    let key = if archive { "fandol" } else { &spec.id };
    let dir = root.join(&spec.dir);
    fs::create_dir_all(&dir)?;
    let http = client()?;
    let mut urls = SOURCES[key].clone();
    if !cn {
        progress("probing", 0, None);
        let size = if archive {
            21574196
        } else {
            spec.expected_bytes
        };
        let scores = thread::scope(|pool| {
            let handles: Vec<_> = urls
                .iter()
                .map(|url| pool.spawn(|| probe(&http, url, size)))
                .collect();
            handles
                .into_iter()
                .map(|h| h.join().unwrap().unwrap_or(Duration::MAX))
                .collect::<Vec<_>>()
        });
        let mut ranked: Vec<_> = urls.into_iter().zip(scores).collect();
        ranked.sort_by_key(|(_, score)| *score);
        urls = ranked.into_iter().map(|v| v.0).collect();
    }
    let mut last = None;
    // One last chance for a slow but reachable mirror if all others fail.
    let mut slow = None;
    let mut urls = urls.into_iter().peekable();
    while let Some(url) = urls.next().or_else(|| slow.take()) {
        let fallback = urls.peek().is_some();
        if last.is_some() {
            progress("retry", 0, None);
        }
        let result = (|| -> Result<()> {
            // Bound stalled reads via the blocking client. A per-request deadline
            // would also abort a healthy 53 MB stream after 30 seconds.
            let response = http.get(&url).send()?.error_for_status()?;
            let limit = if archive {
                32 * 1024 * 1024
            } else {
                spec.expected_bytes
            };
            let total = response.content_length().filter(|&n| n > 0);
            ensure!(total.is_none_or(|n| n <= limit), "文件过大");
            let mut file = NamedTempFile::new_in(&dir)?;
            let mut input = response.take(limit + 1);
            let mut buf = vec![0; 128 * 1024];
            let mut done = 0;
            let mut tick = Instant::now();
            let mut checkpoint = (tick, 0);
            progress("downloading", 0, total);
            loop {
                let n = input.read(&mut buf)?;
                if n == 0 {
                    break;
                }
                done += n as u64;
                ensure!(done <= limit, "超过下载上限");
                // A fast Range probe can still lead to a throttled full response.
                if fallback && checkpoint.0.elapsed() >= Duration::from_secs(6) {
                    let rate = (done - checkpoint.1) as f64 / checkpoint.0.elapsed().as_secs_f64();
                    if rate < 128. * 1024. {
                        slow = Some(url);
                        bail!("下载持续低于 128 KiB/s")
                    }
                    checkpoint = (Instant::now(), done);
                }
                file.write_all(&buf[..n])?;
                if tick.elapsed() >= Duration::from_millis(125) {
                    progress("downloading", done, total);
                    tick = Instant::now();
                }
            }
            progress("verifying", done, total);
            if archive {
                extract(&dir, file, batch)
            } else {
                verify(&mut file, spec)?;
                file.persist(dir.join(&spec.filename))?;
                Ok(())
            }
        })();
        match result {
            Ok(()) => return Ok(()),
            Err(e) => last = Some(e),
        }
    }
    Err(last.context("无镜像")?)
}

fn verify(file: &mut NamedTempFile, spec: &CacheSpec) -> Result<()> {
    ensure!(spec.verify(file.as_file_mut())?, "SHA-256 校验失败");
    file.as_file().sync_all()?;
    Ok(())
}

fn extract(dir: &Path, mut file: NamedTempFile, batch: &Batch) -> Result<()> {
    file.rewind()?;
    let decoder = lzma_rust2::XzReader::new(file, false);
    let mut tar = tar::Archive::new(decoder.take(128 * 1024 * 1024));
    let mut verified = BTreeMap::new();
    for entry in tar.entries()? {
        let mut entry = entry?;
        if !entry.header().entry_type().is_file() {
            continue;
        }
        let path = entry.path()?.into_owned();
        if let Some(s) = batch.iter().find(|s| {
            path.file_name() == Some(s.filename.as_ref()) && entry.size() == s.expected_bytes
        }) {
            let mut out = NamedTempFile::new_in(dir)?;
            std::io::copy(&mut entry, &mut out)?;
            verify(&mut out, s)?;
            verified.insert(&s.filename, out);
        }
    }
    ensure!(verified.len() == batch.len(), "Fandol 字体包不完整");
    for (name, file) in verified {
        file.persist(dir.join(name))?;
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn local_and_online_results() -> Result<()> {
        assert!(search(&json!({"query":"Sydney"})).is_err());
        assert_eq!(
            search(&json!({"query":"Sydney","mode":"offline"}))?[0]["source"],
            "OfflineCities"
        );
        let results=places(br#"[{"lat":"-33.86","lon":"151.21","display_name":"Sydney"},{"lat":"NaN","lon":"0","display_name":"x"}]"#.as_slice())?;
        assert_eq!(results.as_array().unwrap().len(), 1);
        assert_eq!(results[0]["timezone"], "Australia/Sydney");
        Ok(())
    }
    #[test]
    fn manifest_and_rejection() -> Result<()> {
        let cache = tempfile::tempdir()?;
        let state = Downloads::new(cache.path().to_owned());
        let info = state.status();
        assert_eq!(jobs(&info, true).len(), 6);
        assert_eq!(jobs(&info, false).len(), 3);
        for s in SPECS.iter() {
            let key = if s.id.starts_with("fandol_") {
                "fandol"
            } else {
                &s.id
            };
            assert!(SOURCES[key].len() >= 2);
            let mut f = NamedTempFile::new_in(cache.path())?;
            f.as_file_mut().set_len(s.expected_bytes)?;
            assert!(verify(&mut f, s).is_err());
        }
        Ok(())
    }
    #[test]
    #[ignore = "downloads astronomy data from public mirrors"]
    fn live_cache() -> Result<()> {
        let root = tempfile::tempdir()?;
        let state = Downloads::new(root.path().to_owned());
        let data = state.run(false, |v| {
            if v["stage"] != "downloading" {
                eprintln!("{}", v["message"]);
            }
        })?;
        assert_eq!(data["offline_ready"], true, "{data}");
        Ok(())
    }
    #[test]
    #[ignore = "downloads seven fonts and checks hot refresh with local astronomy data"]
    fn live_fonts() -> Result<()> {
        let root = tempfile::tempdir()?;
        for spec in SPECS.iter().filter(|s| s.dir != "fonts") {
            let dir = root.path().join(&spec.dir);
            fs::create_dir_all(&dir)?;
            fs::copy(
                starmap_core::default_cache()
                    .join(&spec.dir)
                    .join(&spec.filename),
                dir.join(&spec.filename),
            )?;
        }
        let state = Downloads::new(root.path().to_owned());
        let mut engine = starmap_core::StudioEngine::new(root.path());
        let input: Value = serde_json::from_str(include_str!("../../rust/qa/sydney.json"))?;
        let before = engine.render(&input)?;
        let concurrency = std::sync::atomic::AtomicUsize::new(0);
        let fonts = state.run(true, |v| {
            concurrency.fetch_max(
                v["fonts"]["transfers"].as_array().unwrap().len(),
                std::sync::atomic::Ordering::Relaxed,
            );
        })?;
        assert_eq!(concurrency.into_inner(), 3);
        assert_eq!(fonts["fonts"]["ready"], true, "{fonts}");
        assert!(before["items"] != engine.render(&input)?["items"]);
        Ok(())
    }
}
