// Single-u32 SeedSequence, PCG XSL RR 128/64 and double normal sampling.
// Compatible with the legacy renderer's default_rng; attribution in licenses/.
use crate::tables::{FI, KI, WI};

fn mix(x: u32, h: &mut u32, mult: u32) -> u32 {
    let z = x ^ *h;
    *h = h.wrapping_mul(mult);
    let z = z.wrapping_mul(*h);
    z ^ (z >> 16)
}
fn seed_words(seed: u32) -> [u64; 4] {
    let mut h = 0x43b0d7e5;
    let mut stir = |x| mix(x, &mut h, 0x931e8875);
    let mut pool = [seed, 0, 0, 0].map(&mut stir);
    for from in 0..4 {
        for to in 0..4 {
            if from != to {
                let z = pool[to]
                    .wrapping_mul(0xca01f9dd)
                    .wrapping_sub(stir(pool[from]).wrapping_mul(0x4973f715));
                pool[to] = z ^ (z >> 16);
            }
        }
    }
    let mut h = 0x8b51f9dd;
    let data: [u32; 8] = std::array::from_fn(|i| mix(pool[i % 4], &mut h, 0x58f38ded));
    std::array::from_fn(|i| u64::from(data[i * 2]) | (u64::from(data[i * 2 + 1]) << 32))
}

const M: u128 = (2549297995355413924u128 << 64) | 4865540595714422341;
pub const GRAIN_BATCH: usize = 5;

pub struct Normal {
    state: u128,
    step: u128,
}
impl Normal {
    pub fn new(seed: u32) -> Self {
        let [a, b, c, d] = seed_words(seed).map(u128::from);
        let step = (((c << 64) | d) << 1) | 1;
        let mut r = Self {
            state: ((a << 64) | b).wrapping_add(step),
            step,
        };
        r.next();
        r
    }
    fn next(&mut self) -> u64 {
        self.state = self.state.wrapping_mul(M).wrapping_add(self.step);
        Self::output(self.state)
    }
    fn output(state: u128) -> u64 {
        let x = (state ^ (state >> 64)) as u64;
        x.rotate_right((state >> 122) as u32)
    }
    fn uniform(&mut self) -> f64 {
        (self.next() >> 11) as f64 / 9007199254740992.0
    }
    pub fn sample(&mut self) -> f64 {
        const R: f64 = 3.654152885361009;
        const INV: f64 = 0.2736612373297583;
        loop {
            let word = self.next();
            let layer = (word & 255) as usize;
            let mag = (word >> 9) & ((1u64 << 52) - 1);
            let x = mag as f64 * WI[layer];
            let value = if word & 256 == 0 { x } else { -x };
            if mag < KI[layer] {
                return value;
            }
            if layer == 0 {
                loop {
                    let dx = -INV * (-self.uniform()).ln_1p();
                    let dy = -(-self.uniform()).ln_1p();
                    if 2.0 * dy > dx * dx {
                        return if mag & 256 == 0 { R + dx } else { -R - dx };
                    }
                }
            }
            let y = FI[layer] + (FI[layer - 1] - FI[layer]) * self.uniform();
            if y < (-0.5 * x * x).exp() {
                return value;
            }
        }
    }

    pub fn grain(&mut self) -> f32 {
        (0.87 * self.sample()) as f32
    }

    // A rejected candidate can consume extra words. Replay the entire batch
    // from its uncommitted starting state using the scalar sampler.
    #[cold]
    #[inline(never)]
    fn replay_grain(&mut self) -> [f32; GRAIN_BATCH] {
        std::array::from_fn(|_| self.grain())
    }

    pub fn grain_batches(&mut self) -> impl Iterator<Item = [f32; GRAIN_BATCH]> + '_ {
        // Compose the original PCG step s -> M*s + step modulo 2^128.
        // These affine maps give consecutive states from a single input.
        let (mut a, mut b) = (1_u128, 0_u128);
        let maps: [_; GRAIN_BATCH] = std::array::from_fn(|_| {
            a = a.wrapping_mul(M);
            b = b.wrapping_mul(M).wrapping_add(self.step);
            (a, b)
        });
        std::iter::repeat_with(move || {
            let states = maps.map(|(a, b)| self.state.wrapping_mul(a).wrapping_add(b));
            let mut accepted = true;
            let grains = states.map(|state| {
                let word = Self::output(state);
                let layer = (word & 255) as usize;
                let mag = (word >> 9) & ((1u64 << 52) - 1);
                accepted &= mag < KI[layer];
                let x = mag as f64 * WI[layer];
                let value = if word & 256 == 0 { x } else { -x };
                (0.87 * value) as f32
            });
            if accepted {
                self.state = states[GRAIN_BATCH - 1];
                grains
            } else {
                self.replay_grain()
            }
        })
    }
}
#[test]
fn seed_42_reference() {
    let mut rng = Normal::new(42);
    assert_eq!(rng.state, 274674114334540486603088602300644985544);
    for v in [
        0.30471707975443135,
        -1.0399841062404955,
        0.7504511958064572,
        0.9405647163912139,
    ] {
        assert_eq!(rng.sample(), v);
    }
}

#[test]
fn grain_samples_and_state_match_scalar() {
    for seed in [0, 42, 187, u32::MAX] {
        let mut scalar = Normal::new(seed);
        let mut batched = Normal::new(seed);
        let mut extra_words = 0;
        for _ in 0..100_000 {
            let actual = batched.grain_batches().next().unwrap();
            let mut predicted = scalar.state;
            for grain in actual {
                predicted = predicted.wrapping_mul(M).wrapping_add(scalar.step);
                let expected = (0.87 * scalar.sample()) as f32;
                assert_eq!(grain.to_bits(), expected.to_bits());
            }
            assert_eq!(batched.state, scalar.state);
            extra_words += usize::from(predicted != scalar.state);
        }
        assert!(extra_words > 0);
    }
}
