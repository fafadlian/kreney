"""Vectorised 2D Perlin-style gradient noise and fractal helpers (numpy, float32)."""
import numpy as np

class Perlin:
    def __init__(self, seed, size=4096):
        r = np.random.default_rng(seed)
        self.size = size
        self.perm = np.concatenate([r.permutation(size)] * 2).astype(np.int32)
        ang = r.uniform(0, 2 * np.pi, size)
        self.gx = np.cos(ang).astype(np.float32)
        self.gy = np.sin(ang).astype(np.float32)

    def __call__(self, x, y):
        s = self.size
        xi = np.floor(x).astype(np.int64)
        yi = np.floor(y).astype(np.int64)
        xf = (x - xi).astype(np.float32)
        yf = (y - yi).astype(np.float32)
        xi %= s
        yi %= s
        p = self.perm

        def g(ix, iy, dx, dy):
            h = p[(p[ix] + iy) % s] % s
            return self.gx[h] * dx + self.gy[h] * dy

        n00 = g(xi, yi, xf, yf)
        n10 = g((xi + 1) % s, yi, xf - 1, yf)
        n01 = g(xi, (yi + 1) % s, xf, yf - 1)
        n11 = g((xi + 1) % s, (yi + 1) % s, xf - 1, yf - 1)
        u = xf * xf * xf * (xf * (xf * 6 - 15) + 10)
        v = yf * yf * yf * (yf * (yf * 6 - 15) + 10)
        a = n00 + u * (n10 - n00)
        b = n01 + u * (n11 - n01)
        return (a + v * (b - a)) * 1.414


def fbm(P, X, Y, base_wl, octaves, gain=0.5, lac=2.0, offset=0.0):
    """Sum of octaves; first wavelength base_wl (km). Returns roughly [-1, 1]."""
    out = np.zeros_like(X, dtype=np.float32)
    amp, wl, norm = 1.0, base_wl, 0.0
    for o in range(octaves):
        out += amp * P(X / wl + offset + o * 17.31, Y / wl - offset + o * 9.73)
        norm += amp
        amp *= gain
        wl /= lac
    return out / norm


def ridged(P, X, Y, base_wl, octaves, gain=0.55, lac=2.0, offset=0.0):
    """Ridged multifractal in [0, 1]: sharp crests, useful for mountain spurs."""
    out = np.zeros_like(X, dtype=np.float32)
    amp, wl, norm, weight = 1.0, base_wl, 0.0, np.ones_like(X, dtype=np.float32)
    for o in range(octaves):
        n = 1.0 - np.abs(P(X / wl + offset + o * 5.17, Y / wl + offset - o * 3.11))
        n = n * n * weight
        weight = np.clip(n * 1.6, 0, 1)
        out += amp * n
        norm += amp
        amp *= gain
        wl /= lac
    return out / norm
