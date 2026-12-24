use crate::random::{GRAIN_BATCH, Normal};

// Catmull–Rom, with truncated and renormalized taps at each edge.
// The source's F-mode interpolator rounds the horizontal result to f32.
fn cubic(x: f64) -> f64 {
    let x = x.abs();
    if x < 1.0 {
        (1.5 * x - 2.5) * x * x + 1.0
    } else if x < 2.0 {
        -0.5 * (((x - 5.) * x + 8.) * x - 4.)
    } else {
        0.0
    }
}
struct Kernel {
    first: usize,
    weights: Vec<f64>,
}
fn axis(src: usize, start: f32, end: f32, len: usize) -> Vec<Kernel> {
    let step = (end - start) as f64 / len as f64;
    (0..len)
        .map(|i| {
            let middle = start as f64 + (i as f64 + 0.5) * step;
            let first = (middle - 1.5) as usize;
            let last = ((middle + 2.5) as usize).min(src);
            let mut weights: Vec<_> = (first..last)
                .map(|k| cubic((k as f64 - middle) + 0.5))
                .collect();
            let sum: f64 = weights.iter().sum();
            for weight in &mut weights {
                *weight /= sum;
            }
            Kernel { first, weights }
        })
        .collect()
}
fn blend(k: &Kernel, samples: &[f32], stride: usize) -> f32 {
    k.weights
        .iter()
        .enumerate()
        .map(|(i, w)| *w * samples[(k.first + i) * stride] as f64)
        .sum::<f64>() as f32
}
// Resolve the source rows once per output row. Keep the same f64 summation
// order and round to f32 before applying the octave amplitude.
fn vertical<const T: usize>(dst: &mut [f32], rows: [&[f32]; T], weights: [f64; T], amplitude: f32) {
    for row in &rows {
        assert_eq!(row.len(), dst.len());
    }
    for (x, pixel) in dst.iter_mut().enumerate() {
        let mut sum = -0.0_f64;
        for t in 0..T {
            sum += weights[t] * rows[t][x] as f64;
        }
        *pixel += amplitude * (sum as f32);
    }
}

fn add_octave(noise: &mut [f32], n: usize, src: &[f32], size: usize, amplitude: f32) {
    if size == n {
        for (v, s) in noise.iter_mut().zip(src) {
            *v += amplitude * s;
        }
        return;
    }
    let cols = axis(size, 0., size as f32, n);
    let mut cache: [(usize, Vec<f32>); 4] =
        std::array::from_fn(|_| (usize::MAX, Vec::with_capacity(n)));
    // Match the 256-row resize boxes. Their endpoints are rounded to f32
    // independently, so a single full-image resize is not interchangeable.
    let scale = size as f64 / n as f64;
    for top in (0..n).step_by(256) {
        let bottom = (top + 256).min(n);
        let rows = axis(
            size,
            (top as f64 * scale) as f32,
            (bottom as f64 * scale) as f32,
            bottom - top,
        );
        for (j, k) in rows.iter().enumerate() {
            let dst = &mut noise[(top + j) * n..(top + j + 1) * n];
            let row = {
                // At most four consecutive source rows, so live slots never alias.
                // Check absolute row indices even across resize box boundaries.
                for r in k.first..k.first + k.weights.len() {
                    let (index, buf) = &mut cache[r % 4];
                    if *index != r {
                        let input = &src[r * size..(r + 1) * size];
                        buf.clear();
                        buf.extend(cols.iter().map(|col| blend(col, input, 1)));
                        *index = r;
                    }
                }
                |i: usize| cache[i % 4].1.as_slice()
            };
            let r = k.first;
            match *k.weights.as_slice() {
                [a, b, c, d] => vertical(
                    dst,
                    [row(r), row(r + 1), row(r + 2), row(r + 3)],
                    [a, b, c, d],
                    amplitude,
                ),
                [a, b, c] => vertical(dst, [row(r), row(r + 1), row(r + 2)], [a, b, c], amplitude),
                [a, b] => vertical(dst, [row(r), row(r + 1)], [a, b], amplitude),
                [a] => vertical(dst, [row(r)], [a], amplitude),
                _ => unreachable!("invalid cubic kernel"),
            }
        }
    }
}
fn noise_field(n: usize, rng: &mut Normal) -> Vec<f32> {
    let mut field = vec![0.; n * n];
    for (size, weight) in [
        (13, 0.32),
        (24, 0.27),
        (46, 0.23),
        (96, 0.18),
        (198, 0.14),
        (375, 0.12),
        (800, 0.085),
        (1750, 0.06),
        (3300, 0.05),
    ] {
        let side = size.min(n);
        let src: Vec<_> = (0..side * side).map(|_| rng.sample() as f32).collect();
        add_octave(&mut field, n, &src, side, weight);
    }
    field
}
// Only the radius-dependent terms can be shared. In particular, the
// projection and the dusk tint still use each pixel's own x and noise.
struct Radial {
    outer: [f32; 3],
    rho: f32,
    sin: f32,
    cos: f32,
    dusk_falloff: f32,
}

impl Radial {
    #[inline]
    fn new(rho: f32) -> Self {
        let halo = (-(1. - rho).abs() * 29.).exp();
        let rim = (-(1. - rho).abs() * 190.).exp();
        let outer = std::array::from_fn(|i| {
            [6., 19., 38.][i] + halo * [10., 36., 54.][i] + rim * [55., 110., 126.][i]
        });
        if rho > 1.0 {
            return Self {
                outer,
                rho,
                sin: 0.,
                cos: 0.,
                dusk_falloff: 0.,
            };
        }
        let ang = rho * std::f32::consts::FRAC_PI_2;
        Self {
            outer,
            rho,
            sin: ang.sin(),
            cos: ang.cos(),
            dusk_falloff: (-((rho - 0.74) / 0.61).powi(2)).exp(),
        }
    }

    #[inline]
    fn shade(&self, x: f32, y: f32, v: f32, pole: [f32; 3]) -> [f32; 3] {
        if self.rho > 1.0 {
            return self.outer;
        }
        let lat = (pole[0] * x + pole[1] * y) * self.sin / self.rho.max(1e-6) + pole[2] * self.cos;
        let t = (lat + 0.055 * v).abs();
        let band = (-(t / 0.209).powi(2)).exp() * (0.72 * v).exp();
        let core = (-(t / 0.077).powi(2)).exp() * (1.14 * v).exp();
        let dusk = (0.48 + 0.42 * y - 0.26 * x + 0.12 * v) * self.dusk_falloff;
        std::array::from_fn(|i| {
            self.outer[i]
                + ([5., 13., 31.][i]
                    + dusk * [22., 46., 71.][i]
                    + band * [32., 36., 42.][i]
                    + core * [65., 50., 37.][i])
        })
    }
}

fn shade_row(base: &mut Vec<[f32; 3]>, xy: &[f32], y: f32, noise: &[f32], pole: [f32; 3]) {
    let n = xy.len();
    for i in 0..n {
        base.push(Radial::new(xy[i].hypot(y)).shade(xy[i], y, noise[i], pole));
    }
}
fn add_grain(rng: &mut Normal, base: &[[f32; 3]], image: &mut [u8]) {
    let (pixels, rest) = image.as_chunks_mut::<3>();
    assert!(rest.is_empty() && pixels.len() == base.len());
    let (src, tail) = base.as_chunks::<GRAIN_BATCH>();
    let (dst, last) = pixels.as_chunks_mut::<GRAIN_BATCH>();
    for c in 0..3 {
        // Finish each channel, including its tail, before advancing to the next.
        for ((colors, out), grains) in src.iter().zip(dst.iter_mut()).zip(rng.grain_batches()) {
            for j in 0..GRAIN_BATCH {
                out[j][c] = (colors[j][c] + grains[j]).clamp(0., 255.) as u8;
            }
        }
        for (color, pixel) in tail.iter().zip(last.iter_mut()) {
            pixel[c] = (color[c] + rng.grain()).clamp(0., 255.) as u8;
        }
    }
}

pub fn render(n: usize, pole: [f32; 3], seed: u32) -> Vec<u8> {
    assert!(n > 1);
    let mut rng = Normal::new(seed);
    let noise = noise_field(n, &mut rng);
    let bound = 213.0_f32 / 187.0;
    let delta = (bound + bound) / (n - 1) as f32;
    let mut xy: Vec<_> = (0..n).map(|k| k as f32 * delta - bound).collect();
    xy[n - 1] = bound;
    let mut image = vec![0; n * n * 3];
    // In v1.9 grain is generated one channel at a time, within 144-row strips.
    for y0 in (0..n).step_by(144) {
        let y1 = (y0 + 144).min(n);
        let mut base = Vec::with_capacity(n * (y1 - y0));
        for y in y0..y1 {
            shade_row(&mut base, &xy, xy[y], &noise[y * n..(y + 1) * n], pole);
        }
        add_grain(&mut rng, &base, &mut image[y0 * n * 3..y1 * n * 3]);
    }
    image
}

#[cfg(test)]
mod tests {
    use super::*;
    fn reference_sky(x: f32, y: f32, v: f32, pole: [f32; 3]) -> [f32; 3] {
        let rho = x.hypot(y);
        let ang = rho * std::f32::consts::FRAC_PI_2;
        let lat = (pole[0] * x + pole[1] * y) * ang.sin() / rho.max(1e-6) + pole[2] * ang.cos();
        let t = (lat + 0.055 * v).abs();
        let halo = (-(1. - rho).abs() * 29.).exp();
        let rim = (-(1. - rho).abs() * 190.).exp();
        let band = (-(t / 0.209).powi(2)).exp() * (0.72 * v).exp();
        let core = (-(t / 0.077).powi(2)).exp() * (1.14 * v).exp();
        let dusk = (0.48 + 0.42 * y - 0.26 * x + 0.12 * v) * (-((rho - 0.74) / 0.61).powi(2)).exp();
        std::array::from_fn(|i| {
            let outer = [6., 19., 38.][i] + halo * [10., 36., 54.][i] + rim * [55., 110., 126.][i];
            if rho > 1.0 {
                outer
            } else {
                outer
                    + ([5., 13., 31.][i]
                        + dusk * [22., 46., 71.][i]
                        + band * [32., 36., 42.][i]
                        + core * [65., 50., 37.][i])
            }
        })
    }
    fn original(noise: &mut [f32], n: usize, src: &[f32], size: usize, amplitude: f32) {
        if size == n {
            for (v, s) in noise.iter_mut().zip(src) {
                *v += amplitude * s;
            }
            return;
        }
        let cols = axis(size, 0., size as f32, n);
        let mut horizontal = Vec::with_capacity(size * n);
        for row in src.chunks_exact(size) {
            horizontal.extend(cols.iter().map(|k| blend(k, row, 1)));
        }
        // Match the 256-row resize boxes. Their endpoints are rounded to f32
        // independently, so a single full-image resize is not interchangeable.
        let scale = size as f64 / n as f64;
        for top in (0..n).step_by(256) {
            let bottom = (top + 256).min(n);
            let rows = axis(
                size,
                (top as f64 * scale) as f32,
                (bottom as f64 * scale) as f32,
                bottom - top,
            );
            for (j, k) in rows.iter().enumerate() {
                for i in 0..n {
                    noise[(top + j) * n + i] += amplitude * blend(k, &horizontal[i..], n);
                }
            }
        }
    }
    #[test]
    fn uniform_stays_uniform_at_strip_edges() {
        let mut field = vec![0.; 259 * 259];
        add_octave(&mut field, 259, &[1.; 169], 13, 0.5);
        assert!(field.into_iter().all(|x| x == 0.5));
    }
    #[test]
    fn repeatable_and_sensitive_to_sky_and_seed() {
        let p = [0., 1., 0.];
        let a = render(143, p, 42);
        assert_eq!(a, render(143, p, 42));
        assert_ne!(a, render(143, p, 43));
        assert_ne!(a, render(143, [1., 0., 0.], 42));
    }
    #[test]
    fn matches_original_f32_bits_across_strips_and_clipped_edges() {
        let mut rng = Normal::new(42);
        for (size, n) in [
            (1, 9),
            (2, 17),
            (3, 40),
            (13, 255),
            (46, 256),
            (198, 257),
            (375, 513),
            (512, 513),
            (24, 24),
        ] {
            let src: Vec<_> = (0..size * size).map(|_| rng.sample() as f32).collect();
            let mut expected: Vec<_> = (0..n * n).map(|_| rng.sample() as f32).collect();
            let mut actual = expected.clone();
            original(&mut expected, n, &src, size, 0.23);
            add_octave(&mut actual, n, &src, size, 0.23);
            for (i, (a, b)) in expected.iter().zip(actual).enumerate() {
                assert_eq!(a.to_bits(), b.to_bits(), "{size}->{n} at index {i}");
            }
        }
    }

    #[test]
    fn shading_matches_step5_before_grain() {
        let edge = 1.0_f32.to_bits();
        let mut rng = Normal::new(42);
        let mut check = |xy: &[f32], y: f32, pole: [f32; 3]| {
            let noise: Vec<_> = xy.iter().map(|_| rng.sample() as f32).collect();
            let mut actual = vec![[1., 2., 3.]];
            shade_row(&mut actual, xy, y, &noise, pole);
            assert_eq!(actual.len(), xy.len() + 1);
            assert_eq!(actual[0], [1., 2., 3.]);
            for (i, &x) in xy.iter().enumerate() {
                let expected = reference_sky(x, y, noise[i], pole);
                assert_eq!(
                    actual[i + 1].map(f32::to_bits),
                    expected.map(f32::to_bits),
                    "x={x} y={y}"
                );
            }
        };
        // Equal radii, asymmetric pairs straddling the rim, and the origin.
        check(
            &[
                -1.,
                -f32::from_bits(edge + 1),
                -1e-7,
                0.,
                1e-7,
                f32::from_bits(edge - 1),
                1.,
            ],
            0.,
            [1., 0., 0.],
        );
        for n in [2, 3, 143, 144, 145, 5050] {
            let bound = 213.0_f32 / 187.0;
            let delta = (bound + bound) / (n - 1) as f32;
            let mut xy: Vec<_> = (0..n).map(|k| k as f32 * delta - bound).collect();
            xy[n - 1] = bound;
            for y in [0., 0.32, -0.74, 0.9999, 1., -bound, xy[n / 2]] {
                check(&xy, y, [0.7701029, -0.6266669, 0.11931086]);
                check(&xy, y, [0., 0., -1.]);
            }
        }
    }
    #[test]
    fn grain_matches_step6_at_channel_and_strip_boundaries() {
        let mut scalar = Normal::new(42);
        let mut batched = Normal::new(42);
        for len in [
            0,
            1,
            2,
            3,
            4,
            5,
            6,
            7,
            8,
            9,
            145 * 144,
            145,
            5050 * 144,
            5050 * 10,
        ] {
            let base: Vec<_> = (0..len)
                .map(|i| [(i % 256) as f32 + 0.2, 0.5, 254.5])
                .collect();
            let mut expected = vec![0; len * 3];
            let mut actual = vec![0; len * 3];
            for c in 0..3 {
                for (i, rgb) in base.iter().enumerate() {
                    let grain = (0.87 * scalar.sample()) as f32;
                    expected[i * 3 + c] = (rgb[c] + grain).clamp(0., 255.) as u8;
                }
            }
            add_grain(&mut batched, &base, &mut actual);
            assert!(expected == actual, "strip length {len}");
            assert_eq!(batched.sample().to_bits(), scalar.sample().to_bits());
        }
    }
}
