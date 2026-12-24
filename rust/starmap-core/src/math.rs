pub type V = [f64; 3];
pub type M = [V; 3];
pub fn add(a: V, b: V) -> V {
    std::array::from_fn(|i| a[i] + b[i])
}
pub fn sub(a: V, b: V) -> V {
    std::array::from_fn(|i| a[i] - b[i])
}
pub fn scale(a: V, s: f64) -> V {
    a.map(|x| x * s)
}
pub fn dot(a: V, b: V) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}
pub fn norm(a: V) -> f64 {
    dot(a, a).sqrt()
}
pub fn unit(a: V) -> V {
    scale(a, 1. / norm(a))
}
pub fn transpose(a: M) -> M {
    std::array::from_fn(|i| a.map(|r| r[i]))
}
pub fn mv(a: M, x: V) -> V {
    a.map(|r| dot(r, x))
}
pub fn mm(a: M, b: M) -> M {
    let bt = transpose(b);
    a.map(|r| mv(bt, r))
}
pub fn rx(a: f64) -> M {
    let (s, c) = a.sin_cos();
    [[1., 0., 0.], [0., c, -s], [0., s, c]]
}
pub fn rz(a: f64) -> M {
    let (s, c) = a.sin_cos();
    [[c, -s, 0.], [s, c, 0.], [0., 0., 1.]]
}
pub fn direction(ra: f64, dec: f64) -> V {
    let (sa, ca) = ra.sin_cos();
    let (sd, cd) = dec.sin_cos();
    [cd * ca, cd * sa, sd]
}
