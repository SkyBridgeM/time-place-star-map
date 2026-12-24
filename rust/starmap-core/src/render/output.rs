use super::*;
use base64::{Engine, engine::general_purpose::STANDARD};
use std::fmt::Write;
use tiny_skia::Transform;
use tiny_skia::{
    Color, FillRule, FilterQuality, IntSize, Paint, PathSegment, Pixmap, PixmapPaint, Stroke,
};

fn style(ink: Option<Ink>) -> (String, f32) {
    if let Some(Ink([r, g, b], a)) = ink {
        (format!("#{r:02x}{g:02x}{b:02x}"), a)
    } else {
        ("none".into(), 1.)
    }
}
pub fn svg(d: &Design, page: Page) -> Result<Vec<u8>> {
    let (w, h) = d.paper();
    let mut out = format!(
        r##"<svg xmlns="http://www.w3.org/2000/svg" width="{w}mm" height="{h}mm" viewBox="0 0 {w} {h}"><rect width="100%" height="100%" fill="#{}"/><g transform="translate({} {}) scale({})">"##,
        d.colors[0],
        d.x + d.b,
        d.y + d.b,
        d.scale
    );
    for item in page {
        match item {
            Item::Dot(x, y, r, c) => {
                let (v, a) = style(Some(c));
                write!(
                    out,
                    r#"<circle cx="{x}" cy="{y}" r="{r}" fill="{v}" opacity="{a}"/>"#
                )?;
            }
            Item::Image([x, y, w, h], im) => {
                let (mime, bytes) = if im.alpha.is_some() {
                    ("png", im.png()?)
                } else {
                    ("jpeg", im.jpeg()?.as_ref().clone())
                };
                write!(
                    out,
                    r#"<image x="{x}" y="{y}" width="{w}" height="{h}" href="data:image/{mime};base64,"#
                )?;
                STANDARD.encode_string(bytes, &mut out);
                out.push_str("\"/>");
            }
            Item::Path(p, fill, edge, width, _) => {
                let (fc, fa) = style(fill);
                let (sc, sa) = style(edge);
                out.push_str("<path d=\"");
                out.push_str(&path_data(&p)?);
                write!(
                    out,
                    r#"" fill="{fc}" fill-opacity="{fa}" stroke="{sc}" stroke-opacity="{sa}" stroke-width="{width}"/>"#
                )?;
            }
        }
    }
    out.push_str("</g></svg>");
    Ok(out.into_bytes())
}
fn paint(Ink([r, g, b], a): Ink) -> Paint<'static> {
    let mut p = Paint::default();
    p.set_color_rgba8(r, g, b, (a * 255.).round_ties_even() as u8);
    p
}
pub fn png(d: &Design, page: Page) -> Result<Vec<u8>> {
    let unit = 4000. / d.h;
    let mut canvas =
        Pixmap::new((4000. * d.w / d.h).round_ties_even() as u32, 4000).context("PNG 尺寸")?;
    let [r, g, b] = rgb(&d.colors[0])?;
    canvas.fill(Color::from_rgba8(r, g, b, 255));
    let k = unit * d.scale;
    let t = Transform::from_row(k, 0., 0., k, d.x * unit, d.y * unit);
    for item in page {
        match item {
            Item::Dot(x, y, r, c) => {
                let p = PathBuilder::from_circle(x, y, r).context("星点")?;
                canvas.fill_path(&p, &paint(c), FillRule::Winding, t, None)
            }
            Item::Path(p, fill, edge, width, _) => {
                if let Some(c) = fill {
                    canvas.fill_path(&p, &paint(c), FillRule::Winding, t, None)
                }
                if let Some(c) = edge {
                    canvas.stroke_path(
                        &p,
                        &paint(c),
                        &Stroke {
                            width,
                            ..Default::default()
                        },
                        t,
                        None,
                    )
                }
            }
            Item::Image([x, y, w, h], im) => {
                let ts = Transform::from_row(
                    w * k / im.w as f32,
                    0.,
                    0.,
                    h * k / im.h as f32,
                    x * k + t.tx,
                    y * k + t.ty,
                );
                let src = Pixmap::from_vec(
                    im.rgba(true),
                    IntSize::from_wh(im.w, im.h).context("底图尺寸")?,
                )
                .context("底图")?;
                canvas.draw_pixmap(
                    0,
                    0,
                    src.as_ref(),
                    &PixmapPaint {
                        quality: FilterQuality::Bilinear,
                        ..Default::default()
                    },
                    ts,
                    None,
                );
            }
        }
    }
    Ok(canvas.encode_png()?)
}

pub(super) fn path_data(p: &tiny_skia::Path) -> Result<String> {
    let mut out = String::new();
    for seg in p.segments() {
        match seg {
            PathSegment::MoveTo(a) => write!(out, "M{} {}", a.x, a.y)?,
            PathSegment::LineTo(a) => write!(out, "L{} {}", a.x, a.y)?,
            PathSegment::CubicTo(a, b, c) => {
                write!(out, "C{} {} {} {} {} {}", a.x, a.y, b.x, b.y, c.x, c.y)?
            }
            PathSegment::Close => out.push('Z'),
            PathSegment::QuadTo(..) => bail!("二次曲线未升阶"),
        }
    }
    Ok(out)
}
