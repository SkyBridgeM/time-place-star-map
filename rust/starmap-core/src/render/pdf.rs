use super::*;
use flate2::{Compression, write::ZlibEncoder};
use pdf_writer::{Content, Filter, Name, Pdf, Rect, Ref};
use std::{collections::BTreeMap, io::Write};
use tiny_skia::PathSegment;
fn compress(bytes: &[u8]) -> Result<Vec<u8>> {
    let mut z = ZlibEncoder::new(Vec::new(), Compression::default());
    z.write_all(bytes)?;
    Ok(z.finish()?)
}
fn image(pdf: &mut Pdf, id: Ref, next: &mut Ref, im: Image) -> Result<()> {
    let (w, h) = (im.w as i32, im.h as i32);
    let (filter, bytes, mask) = if let Some(alpha) = im.alpha {
        let m = next.bump();
        let bytes = compress(&alpha)?;
        let mut gray = pdf.image_xobject(m, &bytes);
        gray.filter(Filter::FlateDecode);
        gray.width(w).height(h).bits_per_component(8);
        gray.color_space().device_gray();
        (Filter::FlateDecode, compress(&im.rgb)?, Some(m))
    } else {
        (Filter::DctDecode, im.jpeg()?.as_ref().clone(), None)
    };
    let mut stream = pdf.image_xobject(id, &bytes);
    stream.filter(filter);
    stream.width(w).height(h).bits_per_component(8);
    stream.color_space().device_rgb();
    if let Some(m) = mask {
        stream.s_mask(m);
    }
    Ok(())
}
fn circle(c: &mut Content, x: f32, y: f32, r: f32) {
    let k = 0.5522848 * r;
    c.move_to(x + r, y)
        .cubic_to(x + r, y + k, x + k, y + r, x, y + r)
        .cubic_to(x - k, y + r, x - r, y + k, x - r, y)
        .cubic_to(x - r, y - k, x - k, y - r, x, y - r)
        .cubic_to(x + k, y - r, x + r, y - k, x + r, y)
        .close_path();
}
fn color(ink: Ink) -> [f32; 3] {
    ink.0.map(|v| v as f32 / 255.)
}
pub fn write(d: &Design, page: Page, notes: Option<Page>) -> Result<Vec<u8>> {
    let mut pdf = Pdf::new();
    let mut next = Ref::new(1);
    let root = next.bump();
    let tree = next.bump();
    pdf.catalog(root)
        .pages(tree)
        .viewer_preferences()
        .pair(Name(b"PrintScaling"), Name(b"None"));
    let mut pages = vec![];
    let (w, h) = d.paper();
    let media = Rect::new(0., 0., w * PT, h * PT);
    let trim = Rect::new(d.b * PT, d.b * PT, (d.w + d.b) * PT, (d.h + d.b) * PT);
    let mut states = BTreeMap::new();
    for (index, items) in std::iter::once(page).chain(notes).enumerate() {
        let id = next.bump();
        let stream = next.bump();
        pages.push(id);
        let mut images = vec![];
        let mut used = BTreeMap::new();
        let mut c = Content::new();
        let [r, g, b] = color(Ink::solid(if index == 0 {
            &d.colors[0]
        } else {
            "faf7ef"
        })?);
        c.set_fill_rgb(r, g, b)
            .rect(0., 0., w * PT, h * PT)
            .fill_nonzero();
        let k = d.scale * PT;
        c.transform([k, 0., 0., -k, (d.x + d.b) * PT, (h - d.y - d.b) * PT]);
        for item in items {
            c.save_state();
            let (fill, edge, width) = match &item {
                Item::Dot(_, _, _, a) => (Some(*a), None, 0.),
                Item::Path(_, a, b, w, _) => (*a, *b, *w),
                Item::Image(..) => (None, None, 0.),
            };
            let a = fill.map_or(1., |i| i.1);
            let b = edge.map_or(1., |i| i.1);
            if a != 1. || b != 1. {
                let (name, gs) = states.entry((a.to_bits(), b.to_bits())).or_insert_with(|| {
                    let gs = next.bump();
                    pdf.ext_graphics(gs).non_stroking_alpha(a).stroking_alpha(b);
                    (format!("G{}", gs.get()), gs)
                });
                c.set_parameters(Name(name.as_bytes()));
                used.insert(name.clone(), *gs);
            }
            if let Some(i) = fill {
                let [r, g, b] = color(i);
                c.set_fill_rgb(r, g, b);
            }
            if let Some(i) = edge {
                let [r, g, b] = color(i);
                c.set_stroke_rgb(r, g, b).set_line_width(width);
            }
            match item {
                Item::Dot(x, y, r, _) => circle(&mut c, x, y, r),
                Item::Path(p, ..) => {
                    for seg in p.segments() {
                        match seg {
                            PathSegment::MoveTo(p) => c.move_to(p.x, p.y),
                            PathSegment::LineTo(p) => c.line_to(p.x, p.y),
                            PathSegment::CubicTo(p, q, r) => {
                                c.cubic_to(p.x, p.y, q.x, q.y, r.x, r.y)
                            }
                            PathSegment::Close => c.close_path(),
                            PathSegment::QuadTo(..) => bail!("二次曲线未升阶"),
                        };
                    }
                }
                Item::Image([x, y, w, h], im) => {
                    let id = next.bump();
                    let name = format!("Im{}", id.get());
                    image(&mut pdf, id, &mut next, im)?;
                    // Restore top-to-bottom samples under the page's reflected CTM.
                    c.transform([w, 0., 0., -h, x, y + h])
                        .x_object(Name(name.as_bytes()));
                    images.push((name, id))
                }
            }
            match (fill, edge) {
                (Some(_), Some(_)) => {
                    c.fill_nonzero_and_stroke();
                }
                (Some(_), _) => {
                    c.fill_nonzero();
                }
                (_, Some(_)) => {
                    c.stroke();
                }
                _ => {}
            }
            c.restore_state();
        }
        pdf.stream(stream, &compress(&c.finish())?)
            .filter(Filter::FlateDecode);
        let mut p = pdf.page(id);
        p.parent(tree)
            .media_box(media)
            .bleed_box(media)
            .trim_box(trim)
            .contents(stream);
        let mut resources = p.resources();
        if !used.is_empty() {
            let mut dict = resources.ext_g_states();
            for (key, r) in used {
                dict.pair(Name(key.as_bytes()), r);
            }
        }
        if !images.is_empty() {
            let mut dict = resources.x_objects();
            for (key, r) in images {
                dict.pair(Name(key.as_bytes()), r);
            }
        }
    }
    pdf.pages(tree).count(pages.len() as i32).kids(pages);
    Ok(pdf.finish())
}
