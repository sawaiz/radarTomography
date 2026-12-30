// Standalone field replay, no third-party crates. One thread per band and profile.
use std::{
    fs,
    io::Write,
    ops::{Add, Mul, Sub},
};
#[derive(Clone, Copy, Default)]
struct Z(f64, f64);
impl Add for Z {
    type Output = Z;
    fn add(self, b: Z) -> Z {
        Z(self.0 + b.0, self.1 + b.1)
    }
}
impl Sub for Z {
    type Output = Z;
    fn sub(self, b: Z) -> Z {
        Z(self.0 - b.0, self.1 - b.1)
    }
}
impl Mul for Z {
    type Output = Z;
    fn mul(self, b: Z) -> Z {
        Z(self.0 * b.0 - self.1 * b.1, self.0 * b.1 + self.1 * b.0)
    }
}
impl Mul<f64> for Z {
    type Output = Z;
    fn mul(self, b: f64) -> Z {
        Z(self.0 * b, self.1 * b)
    }
}
impl Z {
    fn conj(self) -> Z {
        Z(self.0, -self.1)
    }
    fn p(self) -> f64 {
        self.0 * self.0 + self.1 * self.1
    }
}
struct R(u64);
impl R {
    fn next(&mut self) -> f64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        ((self.0 >> 11) as f64 + 0.5) / 9007199254740992.
    }
    fn pair(&mut self) -> Z {
        let r = (-2. * self.next().ln()).sqrt();
        let (s, c) = (std::f64::consts::TAU * self.next()).sin_cos();
        Z(r * c, r * s)
    }
}
const N: usize = 32 * 13 * 255 * 2;
const RUNS: usize = 128;
fn simulate(band: &str, profile: usize) {
    let buf = fs::read(format!("{band}.bin")).unwrap();
    let mut it = buf
        .chunks_exact(8)
        .map(|x| f64::from_le_bytes(x.try_into().unwrap()));
    let freq: Vec<_> = it.by_ref().take(13).collect();
    let rx: Vec<_> = it.by_ref().take(8160).map(|x| x as usize).collect();
    let cos: Vec<_> = it.by_ref().take(8160).collect();
    let mut read = || {
        (0..N)
            .map(|_| Z(it.next().unwrap(), it.next().unwrap()))
            .collect::<Vec<_>>()
    };
    let base = read();
    let delta = read();
    assert_eq!(it.next(), None);
    // RMS per complex baseline component is one. SNR per scan, then two scans differ.
    let (snr, phase, db, ps): (f64, f64, f64, f64) = [
        (35., 5., 0.3, 100.),
        (60., 0.1, 0.01, 5.),
        (85., 0.002, 0.0003, 0.1),
        (110., 0.0001, 0.00001, 0.01),
    ][profile];
    let noise = 10f64.powf(-snr / 20.);
    let sigma = phase.to_radians();
    let mut rng = R(0xd35a298745ee1
        ^ ((profile + 1) as u64 * 8213)
        ^ if band == "hi" { 0x21f013 } else { 0x713b95 });
    let mut csv = String::from("trial,raw,corrected,whitened\n");
    let mut field = vec![Z::default(); N];
    for trial in 0..3 * RUNS {
        let changed = trial >= 2 * RUNS;
        let save = trial == 2 * RUNS || (trial == RUNS && profile == 0);
        let mut raw = 0.;
        let mut energy = 0.;
        let mut white = 0.;
        // Slowly varying receiver phase and gain across sequential transmitter slots.
        let mut drift: Vec<_> = (0..256).map(|_| rng.pair()).collect();
        for t in 0..32 {
            let tx = rng.pair();
            let delay = rng.pair().0 * ps * 1e-3;
            for z in &mut drift {
                *z = *z * 0.98 + rng.pair() * 0.199;
            }
            for k in 0..13 {
                let start = (t * 13 + k) * 510;
                let mut cross = Z::default();
                let mut den = 0.;
                let phi = std::f64::consts::TAU * (freq[k] - freq[6]) * delay;
                for r in 0..255 {
                    let j = t * 255 + r;
                    let d = drift[rx[j]];
                    let jitter = rng.pair();
                    let (s, c) = (phi + sigma * (tx.0 + d.0 + 0.5 * jitter.0)).sin_cos();
                    let gain = Z(c, s) * 10f64.powf(db * (tx.1 + d.1) / 20.);
                    for p in 0..2 {
                        let i = start + 2 * r + p;
                        let y = gain * (if changed { base[i] + delta[i] } else { base[i] })
                            + rng.pair() * noise;
                        field[i] = y;
                        if cos[j] > 0.866 {
                            cross = cross + y * base[i].conj();
                            den += base[i].p();
                        }
                    }
                }
                // Fit complex transmitter gain on nearby links. Score only opposite links.
                let inv = cross.conj() * (den / cross.p());
                for r in 0..255 {
                    for p in 0..2 {
                        let i = start + 2 * r + p;
                        let y = field[i];
                        let z = y * inv - base[i];
                        field[i] = z;
                        if cos[t * 255 + r] < -0.5 + 1e-6 {
                            raw += (y - base[i]).p();
                            energy += z.p();
                            white += z.p()
                                / (2. * noise * noise
                                    + (1.25 * sigma * sigma + (db * 0.11512925).powi(2))
                                        * base[i].p());
                        }
                    }
                }
            }
        }
        csv.push_str(&format!("{trial},{raw},{energy},{white}\n"));
        // Optional three-tone localization ensemble, independent of score computation.
        if band == "hi"
            && (2 * RUNS..2 * RUNS + 32).contains(&trial)
            && std::env::var_os("ENSEMBLE").is_some()
        {
            let mut file = std::io::BufWriter::new(
                fs::File::create(format!("trial{profile}_{}.bin", trial - 2 * RUNS)).unwrap(),
            );
            for t in 0..32 {
                for k in [0, 6, 12] {
                    let start = (t * 13 + k) * 510;
                    for z in &field[start..start + 510] {
                        for a in [z.0, z.1] {
                            file.write_all(&(a as f32).to_le_bytes()).unwrap();
                        }
                    }
                }
            }
            file.flush().unwrap();
        }
        if save {
            let mut file = std::io::BufWriter::new(
                fs::File::create(format!("{band}{profile}_{changed}.c8")).unwrap(),
            );
            for z in &field {
                for a in [z.0, z.1] {
                    file.write_all(&(a as f32).to_le_bytes()).unwrap();
                }
            }
            file.flush().unwrap();
        }
    }
    fs::write(format!("{band}{profile}.csv"), csv).unwrap();
}
fn main() {
    std::thread::scope(|s| {
        for b in ["lo", "hi"] {
            for j in 0..4 {
                s.spawn(move || simulate(b, j));
            }
        }
    });
}
