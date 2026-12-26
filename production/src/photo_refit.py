# From Infiltrator-Projects/Automotive-Lab, photo_refit.py through fair()
# c2b5ff578dc9b4e65a9bb0d951104f6c9eb5b7b5
"""Smooth, bounded corrections to the assembled car in image space."""

import numpy as np
from scipy import ndimage as nd


def fade(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def sample(img, q, axis):
    # First and last occupied pixel along a scanline, with empty lines omitted.
    mask, _, meta = img
    a, b, w, h = meta["box_xywh"]
    mat = mask[b : b + h, a : a + w][::-1]
    if axis == 0:
        mat = mat.T
    n, m = mat.shape
    valid = mat.any(axis=1)
    if not valid.any():
        return np.zeros_like(q), np.ones_like(q)
    grid = (np.flatnonzero(valid) + 0.5) / n
    part = mat[valid]
    return tuple(
        np.interp(q, grid, y) for y in (part.argmax(axis=1) / m, 1 - part[:, ::-1].argmax(axis=1) / m)
    )


def extent(x, y, q):
    ix = np.clip(np.rint(x * (len(q) - 1)).astype(int), 0, len(q) - 1)
    hi = np.full(q.shape, -np.inf)
    lo = -hi
    np.minimum.at(lo, ix, y)
    np.maximum.at(hi, ix, y)
    pick = np.isfinite(lo)
    return tuple(np.interp(q, q[pick], v[pick]) for v in (lo, hi))


def fair(v, images, dims, wheel):
    """Project the finished body into the principal views and move coherent
    regions towards their observed edges. No separate edits per vertex."""

    x, y, z = (v / dims).T
    u = np.abs(y)

    def smooth(signal, sigma):
        return nd.gaussian_filter1d(nd.median_filter(signal, 3), sigma * len(signal))

    q = np.linspace(0, 1, 161)
    # fair lateral envelope at the roof and hips
    front, rear = [sample(images[k], q, 1) for k in ("front", "rear")]
    ends = np.array([front[1] - 0.5, 0.5 - front[0], rear[1] - 0.5, 0.5 - rear[0]])
    aim = np.median(ends, 0)
    bad_roof = np.median(ends[2:, q > 0.8]) > 0.411 or np.median(ends[:2, q > 0.8]) > 0.411
    left, right = extent(z, y, q)
    # Exclude mirrors and trim spikes
    hull = nd.percentile_filter(np.maximum(-left, right), 28, 7)
    confidence = 1 - 0.65 * fade((np.ptp(ends, axis=0) - 0.09) / 0.12)
    adjust = smooth(np.clip(aim - hull, -0.047, 0.035) * confidence, 0.037)
    if bad_roof:
        adjust *= 0.0
    # only apply above wheels
    r = wheel["radius"] / dims[2]
    wts = fade((z - 0.30) / 0.25)
    ax = wheel["ax"] / dims[0]
    r0 = wheel["radius"] / dims[0]
    wheel_near = np.minimum.reduce([abs(x - s) for s in ax])
    lock = fade((np.hypot(wheel_near / r0, z / r - 1) - 1.026) / 0.32)
    dy = np.interp(z, q, adjust) * wts * lock * y / 0.449
    # project back into the side view and locate the actual end of the boot
    a, b = sample(images["side"], q, 1)
    l, t = extent(z, x, q)
    dx = np.zeros_like(x)
    for pos, delta in [(x, a - l), (1 - x, b - t)]:
        delta = smooth(np.clip(delta, -0.025, 0.025), 0.030)
        dx += np.interp(z, q, delta) * (1 - fade((pos - 0.014) / 0.132)) * lock
    dx *= fade((z - 0.185) / 0.17) * (1 - fade((z - 0.68) / 0.1))
    if bad_roof:
        dx *= 0
    # body crown and sill
    q = np.linspace(0, 1, 241)
    a, b = sample(images["side"], q, 0)
    l, t = extent(x, z, q)
    top = smooth(np.clip(b - t, -0.041, 0.041), 0.013)
    lower = smooth(np.clip(a - l, -0.05, 0.05), 0.018)
    lower *= fade((q - 0.10) / 0.13) * fade((0.92 - q) / 0.16)
    top *= fade((q - 0.03) / 0.09) * fade((0.97 - q) / 0.09)
    top = np.minimum(top, 1 - t)
    top *= 1 - fade((t - 0.90) / 0.1)
    dz = np.interp(x, q, top) * fade((z - 0.37) / 0.19) + np.interp(x, q, lower) * (
        1 - fade((z - 0.23) / 0.2)
    )
    dz *= lock * fade(z / 0.14)
    # Keep the sump and sill above the contact patch when side or end
    # shadows have been included in a bottom contour.
    clear = np.clip(np.median(a[(q > 0.3) & (q < 0.70)]) * 0.81, 0.084, 0.15)
    dz += (
        fade((0.245 - z) / 0.08)
        * fade(z / 0.10)
        * (1.0 - fade((u - 0.26) / 0.14))
        * lock
        * np.clip(clear - z, 0.0, 0.049)
    )
    # Never depress or raise the measured wheel surface.
    dz = np.where(z > 0.993, 0, dz)
    dx *= fade(np.minimum(x, 1 - x) / 0.008)

    return np.stack([dx, dy, dz], 1) * dims
