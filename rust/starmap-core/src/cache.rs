use serde::Deserialize;
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::{
    collections::HashMap,
    fmt::Write,
    fs, io,
    io::Read,
    path::{Path, PathBuf},
    sync::LazyLock,
    time::SystemTime,
};

#[derive(Deserialize)]
pub struct CacheSpec {
    pub id: String,
    pub label: String,
    pub dir: String,
    pub filename: String,
    pub expected_bytes: u64,
    pub sha256: String,
}
impl CacheSpec {
    pub fn verify(&self, file: &mut fs::File) -> io::Result<bool> {
        use std::io::Seek;
        file.rewind()?;
        Ok(file.metadata()?.len() == self.expected_bytes && digest_file(file)? == self.sha256)
    }
}
fn digest_file(file: &mut fs::File) -> io::Result<String> {
    let mut hash = Sha256::new();
    let mut buf = vec![0; 128 * 1024];
    loop {
        let n = file.read(&mut buf)?;
        if n == 0 {
            break;
        }
        hash.update(&buf[..n]);
    }
    Ok(hex(&hash.finalize()))
}
pub static SPECS: LazyLock<Vec<CacheSpec>> =
    LazyLock::new(|| serde_json::from_str(include_str!("../data/cache.json")).unwrap());

#[derive(PartialEq, Eq, Clone, Debug)]
pub(crate) struct Revision {
    len: u64,
    modified: SystemTime,
    created: Option<SystemTime>,
    #[cfg(unix)]
    identity: (u64, u64, i64, i64),
}
pub(crate) fn revision(path: &Path) -> io::Result<Revision> {
    let m = path.metadata()?;
    #[cfg(unix)]
    use std::os::unix::fs::MetadataExt;
    Ok(Revision {
        len: m.len(),
        modified: m.modified()?,
        created: m.created().ok(),
        #[cfg(unix)]
        identity: (m.dev(), m.ino(), m.ctime(), m.ctime_nsec()),
    })
}

pub(crate) fn hex(bytes: &[u8]) -> String {
    bytes
        .iter()
        .fold(String::with_capacity(bytes.len() * 2), |mut s, b| {
            write!(s, "{b:02x}").unwrap();
            s
        })
}

#[derive(Default)]
pub struct DataCache {
    hashes: HashMap<PathBuf, (Revision, String)>,
}
impl DataCache {
    fn digest(&mut self, path: &Path, rev: Revision) -> io::Result<&str> {
        if !self.hashes.get(path).is_some_and(|v| v.0 == rev) {
            let digest = digest_file(&mut fs::File::open(path)?)?;
            if revision(path)? != rev {
                return Err(io::Error::other("file changed during verification"));
            }
            if self.hashes.len() >= 64 {
                self.hashes.clear()
            }
            self.hashes.insert(path.into(), (rev, digest));
        }
        Ok(&self.hashes[path].1)
    }
    fn group(&mut self, root: &Path, fonts: bool) -> Value {
        let mut items = vec![];
        let mut missing = vec![];
        let mut corrupted = vec![];
        for s in SPECS.iter().filter(|s| (s.dir == "fonts") == fonts) {
            let path = root.join(&s.dir).join(&s.filename);
            let rev = revision(&path);
            let actual = rev.as_ref().ok().map(|r| r.len);
            let state = match rev {
                Err(e) if e.kind() == io::ErrorKind::NotFound => {
                    missing.push(&s.filename);
                    "missing"
                }
                Ok(r)
                    if r.len == s.expected_bytes
                        && self.digest(&path, r.clone()).is_ok_and(|h| h == s.sha256) =>
                {
                    "ready"
                }
                _ => {
                    corrupted.push(&s.filename);
                    "corrupted"
                }
            };
            let mut item = json!({"id":s.id,"label":s.label,"filename":s.filename,"expected_bytes":s.expected_bytes,"state":state});
            if !fonts {
                item["actual_bytes"] = json!(actual);
                item["offline_ready"] = json!(state == "ready")
            }
            items.push(item)
        }
        let n = items.len();
        let count = n - missing.len() - corrupted.len();
        let mut out = json!({"ready_count":count,"total_count":n,"missing":missing,"corrupted":corrupted,"busy":false,"error":null,"message":""});
        if fonts {
            out["fonts"] = items.into();
            out["ready"] = json!(count == n);
            out["cache_dir"] = json!(root.join("fonts"));
            out["transfers"] = json!([]);
        } else {
            out["datasets"] = items.into();
            out["offline_ready"] = json!(count == n);
            out["cache_dir"] = json!(root);
            out["stage"] = json!(if count == n { "ready" } else { "needs_data" });
            out["mirror_mode"] = json!(if std::env::var("TPSM_MIRROR")
                .is_ok_and(|s| s.trim().eq_ignore_ascii_case("cn"))
            {
                "cn"
            } else {
                "auto"
            });
            let mut messages = vec![];
            for (key, list) in [("缺少", missing), ("校验失败", corrupted)] {
                if !list.is_empty() {
                    messages.push(format!(
                        "{key}：{}",
                        list.into_iter()
                            .map(String::as_str)
                            .collect::<Vec<_>>()
                            .join("、")
                    ))
                }
            }
            out["message"] = json!(if count == n {
                "天文数据已就绪，可离线计算星位".into()
            } else {
                messages.join("；")
            });
            for k in ["dataset", "label", "downloaded", "total"] {
                out[k] = Value::Null
            }
        }
        out
    }
    pub fn status(&mut self, root: &Path) -> Value {
        let mut v = self.group(root, false);
        v["fonts"] = self.group(root, true);
        v
    }
    pub(crate) fn revisions(&self, root: &Path, long: bool) -> Vec<Option<Revision>> {
        SPECS
            .iter()
            .map(|s| {
                revision(&root.join(&s.dir).join(if long && s.id == "de440s" {
                    "de440.bsp"
                } else {
                    &s.filename
                }))
                .ok()
            })
            .collect()
    }
}

#[test]
fn revision_invalidates_on_same_length_replacement() -> io::Result<()> {
    let root = std::env::temp_dir().join(format!(
        "starmap-cache-{}-{:?}",
        std::process::id(),
        SystemTime::now()
            .duration_since(SystemTime::UNIX_EPOCH)
            .unwrap()
            .as_nanos()
    ));
    fs::create_dir(&root)?;
    let mut cache = DataCache::default();
    let a = root.join("a");
    let b = root.join("b");
    fs::write(&a, b"abc")?;
    let rev = revision(&a)?;
    let hash = cache.digest(&a, rev.clone())?.to_owned();
    assert_eq!(
        hash,
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    );
    assert_eq!(cache.digest(&a, rev.clone())?, hash);
    std::thread::sleep(std::time::Duration::from_millis(10));
    fs::write(&b, b"xyz")?;
    fs::rename(&b, &a)?;
    assert_ne!(cache.digest(&a, revision(&a)?)?, hash);
    assert_eq!(cache.hashes.len(), 1);
    fs::remove_file(a)?;
    fs::remove_dir(root)
}
