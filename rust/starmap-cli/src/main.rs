use anyhow::{Context, Result, bail, ensure};
use serde_json::{Value, json};
use starmap_core::{Project, StudioEngine, search};
use std::{env, fs, path::PathBuf, time::Instant};

const HELP: &str = "starmap-cli render JOB.json --out SCENE.json
starmap-cli export PROJECT.starmap --format svg|png|pdf --out FILE
    [--edition NAME] [--palette NAME] [--size A1|A2|A3|A4|WIDTHxHEIGHT]
    [--bleed 0|3] [--reading-page [true|false] | --no-reading-page] [--repeat N]
starmap-cli search QUERY
starmap-cli data-status";

fn main() -> Result<()> {
    let mut args = env::args().skip(1).peekable();
    let Some(op) = args.next() else {
        println!("{HELP}");
        return Ok(());
    };
    let mut engine = StudioEngine::default();
    match op.as_str() {
        "--help" | "-h" => println!("{HELP}"),
        "search" => {
            let query = args.next().context("missing query")?;
            ensure!(args.next().is_none(), "quote multi-word queries");
            println!("{}", serde_json::to_string_pretty(&search(&query, 5))?)
        }
        "data-status" => println!("{}", serde_json::to_string_pretty(&engine.data_status())?),
        "render" | "export" => {
            let path = PathBuf::from(args.next().context("missing input")?);
            let input = fs::read(&path).with_context(|| path.display().to_string())?;
            let mut out = None;
            let mut format = None;
            let mut repeat = 1usize;
            let mut project = (op == "export")
                .then(|| Project::parse(&input))
                .transpose()?;
            while let Some(flag) = args.next() {
                if flag == "--out" {
                    out = Some(PathBuf::from(args.next().context("--out FILE")?));
                    continue;
                }
                let cfg = project
                    .as_mut()
                    .context("render only supports --out")?
                    .config_mut();
                if flag == "--no-reading-page"
                    || flag == "--reading-page" && args.peek().is_none_or(|v| v.starts_with("--"))
                {
                    cfg["print"]["reading_page"] = json!(flag == "--reading-page");
                    continue;
                }
                let value = args
                    .next()
                    .with_context(|| format!("missing value for {flag}"))?;
                match flag.as_str() {
                    "--format" => format = Some(value),
                    "--repeat" => {
                        repeat = value.parse()?;
                        ensure!(repeat > 0, "--repeat must be positive")
                    }
                    "--edition" | "--palette" => {
                        let st = &mut cfg["studio"];
                        let inks = &st["inks"];
                        if flag == "--palette"
                            || (st["edition"] != value
                                && !inks.as_array().is_some_and(|a| {
                                    matches!(a.len(), 4 | 8)
                                        && a.first().is_some_and(Value::is_array)
                                        && starmap_core::EDITIONS
                                            .iter()
                                            .position(|&e| e == value)
                                            .is_some_and(|i| i < a.len())
                                }))
                        {
                            st.as_object_mut().unwrap().remove("inks");
                        }
                        st[&flag[2..]] = json!(value)
                    }
                    "--size" | "--paper-size" => {
                        let p = &mut cfg["print"];
                        if let Some((w, h)) = value.split_once(['x', 'X', '×']) {
                            p["paper_size"] = json!("custom");
                            p["width_mm"] = json!(w.parse::<f64>()?);
                            p["height_mm"] = json!(h.parse::<f64>()?);
                        } else {
                            p["paper_size"] = json!(value)
                        }
                    }
                    "--bleed" | "--bleed-mm" => {
                        cfg["print"]["bleed_mm"] = json!(value.parse::<f64>()?)
                    }
                    "--reading-page" => {
                        cfg["print"]["reading_page"] = json!(value.parse::<bool>()?)
                    }
                    _ => bail!("unknown option {flag}\n{HELP}"),
                }
            }
            let out = out.context("--out FILE")?;
            ensure!(
                out.canonicalize().ok() != path.canonicalize().ok(),
                "refusing to overwrite input"
            );
            if let Some(p) = project {
                let fmt = format.context("--format svg|png|pdf")?;
                for i in 1..=repeat {
                    let start = Instant::now();
                    let data = engine.export(&p, &fmt)?;
                    let elapsed = start.elapsed();
                    fs::write(&out, &data)?;
                    if repeat > 1 {
                        eprintln!(
                            "run={i} export_ms={:.3} bytes={}",
                            elapsed.as_secs_f64() * 1000.,
                            data.len()
                        )
                    }
                }
            } else {
                let v = engine.render(&serde_json::from_slice(&input)?)?;
                fs::write(out, serde_json::to_vec(&v)?)?
            }
        }
        _ => bail!("{HELP}"),
    }
    Ok(())
}
