"""Ponton body construction from Automotive Lab sections. World coordinates are metres."""

import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from design import P, V
from design import R as paint_atlas

A = np.asarray
pi = np.pi
cuts = json.loads(Path(__file__).with_name("sections.json").read_text())
series = int(P["series"])
# Add mesh UV samples locally so rebuilding the paint never redraws these inset regions.
R = paint_atlas.copy()
R.update(
    paint=(16, 224, 199, 180),
    edge=(33, 434, 260, 75),
    steel=(982, 181, 33, 63),
    head=(678, 319, 62, 64),
    amber=(814, 323, 18, 50),
    red=(680, 431, 143, 22),
    dark=(753, 492, 110, 80),
    glass=(11, 535, 308, 86),
    cap=(703, 36, 114, 114),
    plank=(682, 774, 325, 103),
    rubber=(348, 764, 152, 12),
    silverline=(14, 764, 300, 12),
)


def mix(a, b, t):
    return a + (b - a) * t


def clamp(t):
    return np.clip(t, 0.0, 1.0)


def step(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def coords(x, y, z):
    return np.stack(np.broadcast_arrays(x, y, z), -1)


def uv(tag, u, v):
    a, b, w, h = R[tag]
    return np.stack(
        np.broadcast_arrays((a + 2 + clamp(u) * (w - 4)) / 1024, (b + 2 + clamp(v) * (h - 4)) / 1024), -1
    )


def grid(a, b):
    return np.meshgrid(np.linspace(0, 1, a + 1), np.linspace(0, 1, b + 1))


def lookup(seq, t):
    return np.interp(t, np.linspace(0, 1, len(seq)), seq)


class Body:
    def __init__(self, k, coarse):
        self.k = k
        self.low = coarse
        self.parts = defaultdict(list)
        self.cab = "cabriolet" in k
        self.coupe = "coupe" in k
        self.open = self.cab or self.coupe
        self.pick = "pickup" in k
        self.amb = "ambulance" in k
        self.wagon = "estate" in k or self.amb
        self.police = "police" in k
        self.long = series in (105, 128, 180)
        self.profile = cuts[V[k]["source"]["section"]]
        self.t = A(self.profile["stations"])
        self.L, self.B, self.H, self.wb = self.dims()
        self.b = self.B / 2
        self.z = self.L / 2
        # Map the observed axle midpoint onto the chassis wheelbase.
        self.ax = self.L * np.mean(self.profile["axles"]) + A([-1, 1]) * self.wb / 2
        self.radius = 0.333 if self.long else 0.321
        self.belt = 1.037 if not self.open else 1.012
        self.belt += float(np.clip((self.t[30] - 0.69) * 0.42, -0.013, 0.013))
        self.has_fog = self.long and k != "w180_220"
        self.lamps = {}
        self.sides = 22 if coarse else 40
        self.n = 8 if coarse else 14
        self.ends()

    def dims(self):
        if self.open:
            return 4.7, 1.79, 1.425 if self.cab else 1.53, 2.7
        base = {
            105: (4.68, 2.75),
            120: (4.485, 2.65),
            121: (4.485, 2.65),
            128: (4.75, 2.82),
            180: (4.75, 2.82),
        }
        l, w = base[series]
        if self.k == "w180_220":
            l = 4.715
        if series in [120, 121] and any(s in self.k for s in ("1959", "1961")):
            l = 4.50
        if self.amb:
            l += 0.17
        return l, 1.74, 1.795 if self.amb else 1.61 if self.wagon else 1.56, w

    def ends(self):
        # Fit screen rake at three heights. Extrapolate to the foot of the glass.
        def lengths(h):
            v = np.flatnonzero(self.t > h)
            return v[[0, -1]] / (len(self.t) - 1)

        lo = lengths(0.752)
        hi = lengths(0.911)
        self.fa = float(np.clip(1.45 * lo[0] - 0.45 * hi[0], 0.265, 0.346) * self.L)
        self.fb = float(np.clip(hi[0] + 0.011, 0.353, 0.416) * self.L)
        self.ra = float(np.clip(lo[1] + 0.011, 0.732, 0.821) * self.L)
        self.rb = float(np.clip(hi[1] - 0.01, 0.665, 0.759) * self.L)
        if self.pick:
            self.ra, self.rb = 0.593 * self.L, 0.556 * self.L
        if self.wagon:
            self.ra, self.rb = self.L - 0.265, self.L - 0.427
        if self.cab:
            self.ra, self.rb = 0.723 * self.L, 0.67 * self.L
        self.mid = self.fa + 0.477 * (self.ra - self.fa) if not self.wagon else self.fa + 1.00
        self.hi = self.H - (0.026 if self.cab else 0.119)
        self.base = self.belt - 0.013
        self.lamp_z = 0.178

    def pt(self, x, y, s):
        return coords(x, y, self.z - A(s))

    def sheet(self, name, g, T, ref, crease=False):
        # Select winding from an analytical outward direction. At seams both
        # copies of a vertex receive the same smooth normal.
        g = A(g, float)
        T = A(T, float)
        nr, nc = g.shape[:2]
        n = np.arange(nr * nc).reshape(nr, nc)[:-1, :-1].ravel()
        ix = np.vstack([np.stack([n, n + 1, n + nc + 1], 1), np.stack([n, n + nc + 1, n + nc], 1)])
        arr = g.reshape(-1, 3)
        tris = arr[ix]
        f = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
        r = A(ref)
        if r.ndim == 3:
            r = np.broadcast_to(r, g.shape).reshape(-1, 3)[ix].mean(1)
        flip = (f * r).sum(1) < 0
        ix[flip] = ix[flip, ::-1]
        f[flip] *= -1
        if crease:
            norm = np.broadcast_to(unit(f)[:, None], tris.shape)
        else:
            norm = np.zeros_like(arr)
            for col in ix.T:
                np.add.at(norm, col, f)
            norm = norm.reshape(g.shape)
            for axis in (0, 1):
                z = norm.swapaxes(0, axis)
                v = g.swapaxes(0, axis)
                if np.allclose(v[0], v[-1], atol=1.0e-7):
                    z[0] = z[-1] = z[0] + z[-1]
            norm = unit(norm.reshape(-1, 3))[ix]
        self.parts[name].append((arr[ix], T.reshape(-1, 2)[ix], norm))

    def surface(self, name, g, tag, ref):
        U, V = grid(g.shape[1] - 1, g.shape[0] - 1)
        self.sheet(name, g, uv(tag, U, V), ref)

    def pipe(self, name, p, r, tag="silverline", n=None):
        p = A(p, float).reshape(-1, 3)
        closed = np.linalg.norm(p[-1] - p[0]) < 1e-7
        dp = np.gradient(p, axis=0)
        if closed:
            dp[0] = dp[-1] = p[1] - p[-2]
        tangent = unit(dp)
        direction = np.eye(3)[np.argmin(abs(tangent).max(0))]
        u = unit(np.cross(tangent, direction))
        v = unit(np.cross(tangent, u))
        theta = np.linspace(0, 2 * pi, (n or (4 if self.low else 5)) + 1)[None, :, None]
        ref = u[:, None, :] * np.cos(theta) + v[:, None, :] * np.sin(theta)
        self.surface(name, p[:, None, :] + r * ref, tag, ref)

    def disk(self, name, c, a, b, tag, n=None, bulge=0, outer=0.49):
        c = A(c)
        a = A(a)
        b = A(b)
        ref = unit(np.cross(a, b))
        U, T = grid(n or self.n, 1)
        ang = U * 2 * pi
        x = T * np.cos(ang)
        y = T * np.sin(ang)
        p = c + x[..., None] * a + y[..., None] * b + (bulge * (1 - T * T))[..., None] * ref
        self.sheet(name, p, uv(tag, 0.5 + outer * x, 0.5 - outer * y), ref)

    def box(self, name, c, size, tag):
        c = A(c)
        w = A(size) * 0.5
        for i in range(3):
            a, b = np.eye(3)[[(i + 1) % 3, (i + 2) % 3]] * w
            for sign in [-1, 1]:
                norm = sign * np.eye(3)[i]
                x = c + w * norm
                self.surface(name, A([[x - a - b, x + a - b], [x - a + b, x + a + b]]), tag, norm)

    def width(self, s):
        u = s / self.L
        scan = lookup(self.profile["beam"], np.clip(u, 0.045, 0.953))
        base = np.clip(0.27 * scan + 0.715, 0.946, 0.977)
        haunch = step((u - 0.602) / 0.098) * (1 - step((u - 0.865) / 0.139))
        front = 1 - step((u - 0.213) / 0.187)
        return self.b * (
            base
            + 0.028 * haunch
            + 0.016 * front
            - 0.105 * (1 - step((u - 0.018) / 0.08))
            - 0.114 * step((u - 0.902) / 0.083)
        )

    def upper(self, s):
        u = s / self.L
        # The upper surface follows the sampled STL until it meets the glass.
        lead = lookup(self.t, np.clip(u, 0.061, min(0.263, self.fa / self.L - 0.018)))
        tail = lookup(self.t, np.clip(u, min(0.86, self.ra / self.L + 0.023), 0.931))
        front = self.belt + 0.81 * (lead - lookup(self.t, min(0.263, self.fa / self.L - 0.018)))
        front -= 0.078 * (1 - step((u - 0.015) / 0.073))
        rear = self.belt + 1.07 * (tail - lookup(self.t, min(0.86, self.ra / self.L + 0.023)))
        rear -= 0.114 * step((u - 0.915) / 0.073)
        if self.wagon or self.pick:
            rear = self.belt - 0.048 * step((u - 0.935) / 0.057)
        return np.where(s < self.fa, front, np.where(s > self.ra, rear, self.belt))

    def bottom(self, s):
        y = 0.206 + 0.073 * (1 - step(s / 0.36)) + 0.086 * step((s - self.L + 0.54) / 0.43)
        for j, ax in enumerate(self.ax):
            d = abs(s - ax)
            r = self.radius + 0.045
            y = np.maximum(
                y,
                np.where(d < r, 0.305 + (0.388 if not j else 0.343) * np.sqrt(clamp(1 - (d / r) ** 2)), 0.0),
            )
        return y

    def sidepoint(self, sgn, s, y, off=0.0):
        f = clamp((y - 0.25) / 0.72)
        b = self.width(s)
        return self.pt(sgn * (b * (1 - 0.045 * (1 - f) ** 3 - 0.032 * f**7) + off), y, s)

    def hull(self):
        r = self.radius + 0.045
        xs = [np.linspace(0.103, self.L - 0.115, 13 if self.low else 30)]
        for ax in self.ax:
            xs.extend(
                [
                    ax + r * np.sin(np.linspace(-pi / 2, pi / 2, 9 if self.low else 17)),
                    ax + np.array([-r - 0.007, r + 0.007]),
                ]
            )
        xs.extend([[0.13, 0.182, 0.24, self.L - 0.186, self.L - 0.148]])
        opened = self.pick or self.cab
        if opened:
            a, b = (self.ra + 0.035, self.L - 0.23) if self.pick else (self.fa + 0.174, self.ra - 0.045)
            a, b = round(a, 5), round(b, 5)
            xs.append([a, b])
        x = np.unique(np.round(np.concatenate(xs), 5))
        y = self.bottom(x)
        h = self.upper(x)
        beam = self.width(x)
        shoulder = h - 0.135 - 0.004 * np.sin(x / self.L * pi)
        shoulder += 0.051 * step((x / self.L - 0.61) / 0.09) * (1 - step((x / self.L - 0.85) / 0.14))
        shoulder = np.maximum(shoulder, y + 0.066)
        for sign in (-1, 1):
            # Rounded front wings, a waist molding and a distinct rear haunch.
            levels = A([0, 0.24, 0.62, 0.88, 1.0] if not self.low else [0, 0.55, 1.0])[:, None]
            Y = mix(y, shoulder, levels)
            G = self.sidepoint(sign, x, Y)
            U = x / self.L
            T = uv(
                "left" if sign < 0 else "right",
                (1 - U if sign < 0 else U) if self.amb or self.police else 0.345 + 0.1 * U,
                0.97 - 0.79 * levels,
            )
            self.sheet("coachwork", G, T, [sign, 0, 0])
            cap = self.pt(
                sign * beam[None, :] * A([0.936, 0.879, 0.798, 0.62, 0.35, 0])[:, None],
                mix(shoulder, h, A([0.42, 0.74, 0.85, 0.90, 0.976, 1])[:, None]),
                x[None, :],
            )
            if self.low:
                cap = cap[[1, 2, 3, 5]]
            g = np.concatenate([G[-1:], cap])
            if opened:
                # Cut the deck at the coaming. Separate inward-facing panels
                # close the opening at the same vertices as the top skin.
                i, j = np.searchsorted(x, [a, b])
                lip = 0.646
                height = 0.491 if self.pick else 0.764
                g[-3, i : j + 1, 0] = sign * lip
                g[-3, i : j + 1, 1] = h[i : j + 1] - 0.017
                g[-2, i : j + 1, 0] = sign * lip * 0.62
                self.surface("wings", g[:-2], "paint", [sign * 0.54, 1, 0])
                for deck in (g[-3:, : i + 1], g[-3:, j:]):
                    self.surface("wings", deck, "paint", [0, 1, 0])
                rim = g[-3, i : j + 1]
                for edge, normal in [(rim, [-sign, 0, 0]), (g[-3:, i], [0, 0, -1]), (g[-3:, j], [0, 0, 1])]:
                    bottom = edge.copy()
                    bottom[:, 1] = height
                    self.surface("lining", A([edge, bottom]), "paint" if self.pick else "dark", normal)
                if not self.low:
                    self.pipe("bed_rail", rim, 0.014, "steel" if self.pick else "rubber")
            else:
                self.surface("wings", g, "paint", [sign * 0.54, 1, 0])
            # Fill the arch cavity with a dark inset. Leave the tyre free.
            inner = G[0].copy()
            inner[:, 0] = sign * 0.564
            self.surface("archliners", A([G[0], inner]), "well", [0, -1, 0])
            floor = inner.copy()
            floor[:, 1] = 0.191
            self.surface("archliners", A([inner, floor]), "well", [sign, 0, 0])
            for at, end in ((0, 1), (-1, -1)):
                col = np.concatenate([G[:, at], cap[:, at]])
                axis = col.copy()
                axis[:, 0] = 0
                axis[:, 2] -= end * (0.051 if end > 0 else 0.018)
                mid = (axis + col) * 0.5
                mid[:, 2] = col[:, 2] - end * 0.027
                for pts in [axis, mid]:
                    pts[0, 1] = 0.219
                axis[-1, 2] = col[-1, 2]
                mid[-1, 2] = col[-1, 2]
                self.surface("fascia", A([axis, mid, col]), "edge", [0, 0, end])
            if not self.low:
                for ax in self.ax:
                    xx = x[(abs(x - ax) < r + 0.001)]
                    self.pipe(
                        "mouldings",
                        self.sidepoint(sign, xx, self.bottom(xx) + 0.009, 0.004),
                        0.008,
                        "silverline",
                        4,
                    )
                sill_s = np.linspace(self.ax[0] + r + 0.014, self.ax[1] - r - 0.014, 7)
                self.pipe("mouldings", self.sidepoint(sign, sill_s, 0.257, 0.006), 0.016)
        self.box("chassis", [0, 0.24, 0], [1.135, 0.080, self.L - 0.40], "underside")
        self.box("floor", [0, 0.334, 0], [1.146, 0.158, self.L - 0.34], "well")
        if opened:
            u, v = grid(1, 1)
            self.surface(
                "loadbed",
                self.pt((u - 0.5) * 2 * lip, height, mix(a, b, v)),
                "plank" if self.pick else "dark",
                [0, 1, 0],
            )
            if self.pick:
                for sign in [1, -1]:
                    self.box(
                        "wheel_box", self.pt(sign * 0.577, 0.581, self.ax[-1]), [0.148, 0.18, 0.706], "paint"
                    )
                    if not self.low:
                        self.pipe(
                            "tailgate", self.pt(sign * 0.58, [0.488, 0.952], self.L - 0.121), 0.009, "rubber"
                        )
                if not self.low:
                    for dx in np.linspace(-0.426, 0.426, 5):
                        self.pipe("bed_runner", self.pt(dx, height + 0.004, [a, b]), 0.008, "steel", 4)

    def cabin(self):
        # A single continuous belt-to-roof greenhouse. Quarter windows wrap
        # round the pillars on the same curved surface as the screens.
        top = self.hi

        def span(t):
            ratio = lookup(self.profile["section"], 0.675 + 0.223 * t)
            return self.b * (
                mix(0.855, 0.737, t) + 0.24 * (ratio - mix(0.795, 0.69, t)) + 0.024 * np.sin(pi * t)
            )

        def bnd(t):
            return mix(self.fa, self.fb, t) - 0.021 * np.sin(pi * t), mix(
                self.ra, self.rb, t
            ) + 0.028 * np.sin(pi * t)

        def endmap(sign, u, v, off=0):
            a, b = bnd(v)
            w = span(v)
            j = u * 2 - 1
            s = (a if sign == 1 else b) + sign * (0.186 * j * j + 0.014 * j**6 - off)
            return self.pt(j * w, self.base + v * (top - self.base), s)

        def sidemap(sign, u, v, off=0.0):
            a, b = bnd(v)
            w = span(v)
            s = mix(a + 0.20, b - 0.20, u)
            return self.pt(sign * (w + off), mix(self.base, top, v), s)

        def panel(mapper, sign, rng, ref, tag, style):
            ua, ub, va, vb = rng
            U, VV = grid(4 if self.low else 8, 3 if self.low else 5)
            x, y = U - 0.5, VV - 0.5
            # Rounded window corners and a rubber beading with a plated lip.
            a = clamp((np.abs(x) - 0.29) / 0.21)
            b = clamp((np.abs(y) - 0.24) / 0.26)
            s = U - 0.032 * np.sign(x) * (a * b) ** 2
            t = VV - 0.073 * np.sign(y) * (a * b) ** 2
            g = mapper(sign, mix(ua, ub, s), mix(va, vb, t), 0.007)
            self.sheet(style, g, uv(tag, s if sign > 0 else 1 - s, 1 - t), ref)
            outline = np.concatenate([g[0], g[1:, -1], g[-1, -2::-1], g[-2::-1, 0]])
            if not self.low:
                self.pipe("seals", outline, 0.016, "rubber", 4)
                self.pipe("window_trim", outline + 0.012 * A(ref), 0.009, "silverline", 4)
            else:
                pass

        U, T = grid(4 if self.low else 9, 2 if self.low else 4)
        for sign in [1, -1]:
            ref = [0, 0, sign]
            if self.cab and sign == -1:
                continue
            for func, norm in [(endmap, ref), (sidemap, [sign, 0, 0])]:
                if self.cab and func == sidemap:
                    continue
                q = func(sign, U[0], 0)
                self.surface("scuttle", A([q - [0, 0.072, 0], q]), "edge", norm)
                if not self.low:
                    self.pipe("waist", q + A(norm) * 0.004, 0.010, "silverline", 5)
            if self.cab:
                self.surface("glass", endmap(sign, U, T), "wind", ref)
                self.surface("glass", endmap(sign, U, T), "wind", [0, 0, -1])
                for row in [0, 1]:
                    self.pipe("frame", endmap(sign, U[0], row), 0.021)
                for col in [0, 1]:
                    self.pipe("frame", endmap(sign, col, T[:, 0]), 0.023)
                continue
            self.surface("pillars", endmap(sign, U, T), "paint", ref)
            back = sign == -1
            narrow = 0.097 if back and not self.wagon else 0.057
            panel(
                endmap,
                sign,
                (narrow, 1 - narrow, 0.12 if not back else 0.16, 0.912),
                ref,
                "rear" if back else "wind",
                "glass",
            )
            self.surface("pillars", sidemap(sign, U, T), "paint", [sign, 0, 0])
            if self.pick:
                intervals = [(0.04, 0.926)]
            elif self.wagon:
                intervals = [(0.014, 0.375), (0.4, 0.69), (0.718, 0.978)]
            elif self.coupe:
                intervals = [(0.026, 0.621), (0.641, 0.935)]
            else:
                intervals = [(0.017, 0.504), (0.53, 0.947)]
            for i, (lo, hi) in enumerate(intervals):
                tag = "extraL" if self.amb and i > 0 else ("sideL" if sign < 0 else "sideR")
                panel(sidemap, sign, (lo, hi, 0.065, 0.913), [sign, 0, 0], tag, "glass")
            if not self.low:
                if not self.coupe:
                    self.pipe(
                        "quarterlight",
                        sidemap(
                            sign,
                            mix(intervals[0][0], intervals[0][1], 0.235),
                            np.linspace(0.067, 0.904, 7),
                            0.021,
                        ),
                        0.012,
                    )
                self.pipe("gutter", sidemap(sign, U[0], 1, 0.012), 0.012)
            if self.amb:
                self.pipe("rear_doors", endmap(-1, 0.5, T[:, 0], 0.017), 0.016, "rubber")
        if not self.low:
            for centre in [0.27, 0.73]:
                u = centre + np.linspace(-0.123, 0.121, 9)
                v = 0.174 + 0.257 * (u - centre)
                self.pipe("wipers", endmap(1, u, v, 0.021), 0.009, "rubber")
                self.pipe(
                    "wipers", endmap(1, A([centre - 0.095, centre]), A([0.012, 0.174]), 0.026), 0.007, "steel"
                )
        if self.cab:
            self.interior()
            return
        # Sweep the roof up from its perimeter, rolling into the crown.
        outer = np.concatenate(
            (
                endmap(1, U[0], 1),
                sidemap(1, U[0, 1:], 1),
                endmap(-1, U[0, -2::-1], 1),
                sidemap(-1, U[0, -2::-1], 1),
            )
        )
        centre = self.pt(0, self.H, (self.rb + self.fb) * 0.5)
        angle = np.linspace(0, pi / 2, 4 if self.low else 7)[:, None]
        ring = outer[None, :, :] - centre
        shrink = 1 - np.cos(angle)
        dome = centre + (1 - shrink[..., None] ** 1.32) * ring
        dome[..., 1] = top + (self.H - top) * np.sin(angle)
        tex = uv(
            "roof",
            0.5 + 0.455 * dome[..., 0] / span(1),
            clamp((self.z - dome[..., 2] - self.fb) / (self.rb - self.fb)),
        )
        self.sheet("roof", dome, tex, dome - centre + [0, 0.35, 0])

    def interior(self):
        # Opening, seat backs, dashboard, steering wheel and folded soft top.
        a, b = self.fa + 0.11, self.ra - 0.064
        self.box("interior", self.pt(0, 0.825, (a + b) / 2), [1.23, 0.135, b - a], "dark")
        self.box("dashboard", self.pt(0, 0.985, a + 0.147), [1.28, 0.094, 0.193], "plank")
        for row in [self.fa + 0.88, self.ra - 0.30]:
            for sign in [-1, 1]:
                self.box(
                    "upholstery", self.pt(0.306 * sign, 0.918, row - 0.157), [0.56, 0.083, 0.355], "rubber"
                )
                self.box("upholstery", self.pt(0.306 * sign, 1.033, row), [0.556, 0.292, 0.108], "dark")
                if not self.low:
                    x = np.linspace(-0.251, 0.251, 8) + 0.306 * sign
                    self.pipe("piping", self.pt(x, 1.171, row - 0.052), 0.009)
        if not self.low:
            t = np.linspace(0, pi * 2, 23)
            self.pipe(
                "steering",
                self.pt(0.328 + 0.172 * np.cos(t), 1.049 + 0.141 * np.sin(t), a + 0.39 - 0.082 * np.sin(t)),
                0.016,
                "rubber",
            )
            self.pipe("steering", self.pt([0.15, 0.504], 1.049, a + 0.39), 0.012)
        u, v = grid(self.n, 7)
        cover = self.pt(
            (u - 0.5) * (1.315 + 0.043 * np.sin(pi * v)),
            0.995 + 0.119 * np.sin(pi * v) ** 0.62,
            b - 0.136 + v * 0.354 + 0.035 * np.cos(u * 2 * pi),
        )
        self.surface("tonneau", cover, "rubber", [0, 1, 0])
        for side, ref in [
            (cover[:, 0], [-1, 0, 0]),
            (cover[:, -1], [1, 0, 0]),
            (cover[0], [0, 0, 1]),
            (cover[-1], [0, 0, -1]),
        ]:
            self.surface("tonneau", A([side, side * [1, 0, 1] + [0, 0.927, 0]]), "rubber", ref)

    def brightwork(self):
        for sign in [1, -1]:
            end = self.L - 0.125
            seam1 = self.fa + 0.04
            seam2 = self.mid if not self.open else self.ra - 0.51
            if self.pick:
                seam2 = self.ra - 0.246
            rear = self.ra - 0.30 if not self.wagon else self.fa + 1.98
            line = np.linspace(0.25, end, 13)
            if not self.low:
                self.pipe(
                    "brightwork",
                    self.sidepoint(sign, line, np.minimum(0.831, self.upper(line) - 0.146), 0.002),
                    0.011 if self.long else 0.008,
                )
            if not self.low:
                # Hinge line and handles follow the doors and wing contours.
                doors = [seam2] if self.open or self.pick else [seam2, rear]
                for i, s in enumerate([seam1, *doors]):
                    bottom = max(0.255, float(self.bottom(s) + 0.019))
                    y = np.linspace(bottom, 0.944, 14)
                    loc = s + (0.08 * step((0.67 - y) / 0.31) if i == 2 else 0)
                    self.pipe("joints", self.sidepoint(sign, loc, y, 0.005), 0.005, "rubber", 4)
                    if i > 0:
                        self.pipe(
                            "handles",
                            self.sidepoint(
                                sign,
                                s - np.array([0.20, 0.177, 0.055, 0.038]),
                                0.891,
                                np.array([0.013, 0.034, 0.034, 0.014]),
                            ),
                            0.014,
                            "handle",
                        )
                # Encircle the separate rear fender pressing.
                ar = self.ax[1]
                xx = ar + np.array(
                    [-0.47, -0.49, -0.483, -0.442, -0.39, -0.318, -0.19, 0.005, 0.27, 0.48, 0.655]
                )
                yy = np.minimum(
                    A([0.283, 0.555, 0.657, 0.729, 0.776, 0.802, 0.819, 0.825, 0.824, 0.815, 0.795]),
                    self.upper(xx) - 0.122,
                )
                self.pipe(
                    "haunch",
                    self.sidepoint(sign, xx[2:], yy[2:], 0.008),
                    0.009 if self.long else 0.006,
                    "silverline" if self.long else "paint",
                )
            if self.low or sign == 1:
                continue
            base = self.fa + 0.034
            self.pipe(
                "mirror",
                self.pt([-0.77, -0.851, -0.914], [0.966, 1.026, 1.094], [base, base - 0.035, base - 0.043]),
                0.014,
            )
            t = np.linspace(0, 2 * pi, 17)
            self.pipe(
                "mirror", self.pt(-0.908 + 0.067 * np.cos(t), 1.119 + 0.067 * np.sin(t), base - 0.046), 0.01
            )
            for side in [-1, 1]:
                self.disk(
                    "mirror",
                    self.pt(-0.908, 1.119, base - 0.046),
                    [0.068 * side, 0, 0],
                    [0, 0.068, 0],
                    "mirror" if side < 0 else "steel",
                    16,
                    0.012,
                )
        if self.amb or self.police:
            for sign in [-1, 1]:
                x = 0.433 * sign
                h = self.H - 0.043
                self.box("beacon_base", [x, h + 0.025, 0.027], [0.14, 0.094, 0.149], "steel")
                u, v = grid(8 if self.low else 16, 4)
                r = lookup([0.071, 0.074, 0.068, 0.057, 0.001], v)
                self.surface(
                    "blue_light",
                    coords(x + r * np.cos(2 * pi * u), h + 0.065 + 0.134 * v, 0.027 + r * np.sin(2 * pi * u)),
                    "blue",
                    coords(np.cos(2 * pi * u), v**4, np.sin(2 * pi * u)),
                )

    def wheel(self, i, sign):
        # Axles and tyre tilt stay constant across distance levels.
        s = self.ax[i]
        r = self.radius
        offset = [0.715, 0.735][i]
        center = self.pt(sign * offset, r, s)
        n = 12 if self.low else 24
        theta = np.linspace(0, 2 * pi, n + 1)
        up = np.sin(theta)
        ahead = np.cos(theta)
        axis = A([sign, 0, 0])
        name = "tire_" + str(i) + ("_l" if sign < 0 else "_r")

        def lathe(profile, tag, inside=False):
            h, t = A(profile).T[:, :, None]
            g = center + coords(t * sign, h * up, h * ahead)
            norm = coords(np.broadcast_to((-0.8 if inside else 0.8) * sign, h.shape), up, ahead)
            self.surface(name, g, tag, norm)

        lathe(
            [(r * 0.55, -0.079), (r * 0.86, -0.09), (r * 0.979, -0.067), (r, -0.045)]
            if not self.low
            else [(r * 0.55, -0.079), (r, -0.045)],
            "rubber",
            True,
        )
        lathe([(r, -0.045), (r, 0.045)], "tread")
        lathe(
            [(r, 0.045), (r * 0.979, 0.067), (r * 0.862, 0.091), (r * 0.616, 0.086)]
            if not self.low
            else [(r, 0.045), (r * 0.616, 0.086)],
            "rubber",
        )
        a = A([0, 0, -sign])
        b = A([0, 1, 0])
        self.disk(name, center - axis * 0.079, -a * r * 0.553, b * r * 0.553, "well", n)
        self.disk(name, center + axis * 0.086, a * r * 0.62, b * r * 0.62, "hub", n, 0.012)
        if not self.low:
            lathe([(r * 0.63, 0.084), (r * 0.613, 0.093), (r * 0.59, 0.093)], "silverline")
            lathe([(r * 0.459, 0.095), (r * 0.437, 0.106), (r * 0.399, 0.114)], "silverline")
            self.disk(name, center + axis * 0.112, a * r * 0.401, b * r * 0.401, "cap", n, 0.014, 0.326)
            self.disk(name, center + axis * 0.127, a * 0.061, b * 0.061, "star", 20, 0.001)
            # The polished lip on the wheel and the narrow sidewall rib
            # are separate rings, both concentric with the hub.
            lathe([(r * 0.761, 0.089), (r * 0.753, 0.094), (r * 0.741, 0.09)], "tread")

    def bumper(self, sign):
        end = sign * self.z
        w = self.b
        base = 0.419 if sign == 1 else 0.437
        t = np.linspace(-1, 1, 11 if self.low else 23)
        # A shallow centre bow and radiused wraps onto both wings.
        a = np.sign(t) * (1 - (1 - np.abs(t)) ** 1.77)
        retreat = 0.071 * a * a + 0.244 * np.abs(t) ** 8
        cx = (w + 0.002) * a
        norm = unit(coords(-np.gradient(retreat), 0, -np.gradient(cx))) * -1
        norm[:, 2] *= sign
        core = coords(cx, base, end - sign * (0.045 + retreat))
        phi = np.linspace(0, pi * 2, 4 if self.low else 7)
        rib = (
            norm[:, None, :] * np.cos(phi)[None, :, None]
            + coords(np.zeros_like(phi), np.sin(phi), np.zeros_like(phi))[None, :, :]
        )
        self.surface("bumpers", core[:, None, :] + rib * [0.043, 0.051, 0.043], "steel", rib)
        if not self.low:
            for hand in [-1, 1]:
                u = 0.544 if sign == 1 else 0.517
                self.box(
                    "guards", [hand * u, base + 0.009, end - sign * 0.056], [0.061, 0.235, 0.068], "steel"
                )
                self.pipe(
                    "guards",
                    coords(hand * u, [base - 0.064, base + 0.01, base + 0.079], end - sign * 0.019),
                    0.011,
                    "rubber",
                )
        self.box(
            "plate_mount",
            [0, base + 0.012 if sign == 1 else 0.671, end - sign * (0.019 if sign == 1 else 0.069)],
            [0.44, 0.126, 0.032],
            "silver",
        )
        uu, vv = grid(1, 1)
        area = coords(
            (uu - 0.5) * 0.427 * sign,
            (0.432 if sign == 1 else 0.671) + (0.5 - vv) * 0.109,
            end - sign * (0.001 if sign == 1 else 0.051),
        )
        self.surface("plate", area, "plate", [0, 0, sign])

    def nose(self):
        # Tall grille with crowned top, chrome columns and black air inlets.
        broad = self.open or self.long or series == 121 or any(s in self.k for s in ("1959", "1961"))
        half = 0.254 if broad else 0.221
        ytop = float(np.clip(self.upper(0.16) + 0.013, 0.945, 1.063))
        z = self.z
        p = 12 if not self.low else 6

        def face(u, t, d=0):
            q = u * 2 - 1
            return coords(
                half * q * (1 - 0.116 * t**7 - 0.027 * (1 - t) ** 5),
                mix(0.453, ytop - 0.066 * q * q, t),
                z - 0.035 - 0.025 * q * q - 0.040 * t**2 + d,
            )

        u, v = grid(p, 3 if self.low else 5)
        self.surface("radiator", face(u, v), "grille", [0, 0, 1])
        outline = np.concatenate(
            [face(u[0], 0), face(1, v[1:, 0]), face(u[0, -2::-1], 1), face(0, v[-2::-1, 0])]
        )
        self.pipe("radiator", outline, 0.022, "steel")
        for col in [0, 1]:
            edge = face(col, v[:, 0])
            self.surface("radiator", A([edge, edge - [0, 0, 0.13]]), "steel", [col * 2 - 1, 0, 0])
        crown = face(u[0], 1)
        self.surface("radiator", A([crown, crown - [0, 0.047, 0.111]]), "steel", [0, 1, 0])
        self.pipe("radiator", face(0.5, v[:, 0], 0.008), 0.009)
        for h in [] if self.low else [0.305, 0.57, 0.815]:
            self.pipe("radiator", face(u[0], h, 0.006), 0.006)
        if not self.low:
            self.pipe(
                "bonnet",
                self.pt(
                    0, self.upper(np.linspace(0.137, self.fa, 20)) + 0.004, np.linspace(0.137, self.fa, 20)
                ),
                0.007,
            )
            t = np.linspace(0, 2 * pi, 23)
            self.pipe(
                "emblem",
                coords(0.045 * np.sin(t), ytop + 0.074 + 0.045 * np.cos(t), z - 0.121),
                0.004,
                "silverline",
                4,
            )
            self.pipe("emblem", coords(0, [ytop, ytop + 0.033], z - 0.121), 0.009)
            for a in [0, 2 * pi / 3, 4 * pi / 3]:
                self.pipe(
                    "emblem",
                    coords([0, 0.045 * np.sin(a)], ytop + 0.074 + A([0, 0.044 * np.cos(a)]), z - 0.121),
                    0.004,
                    "silverline",
                    4,
                )
        for hand in [-1, 1]:
            u, v = grid(3, 3)
            self.surface(
                "intake",
                coords(hand * mix(half + 0.018, 0.521, u), 0.551 + v * 0.126, z - 0.069 - 0.019 * u),
                "rubber",
                [0, 0, 1],
            )
            for h in [] if self.low else [0.57, 0.613, 0.655]:
                self.pipe("intake", coords(hand * A([half + 0.014, 0.532]), h, z - A([0.061, 0.079])), 0.007)
            cx = 0.655 if self.long else 0.646
            y = 0.755 if self.long else 0.731
            # Lamp pods merge into the round front wing and extend forward
            # of the sheet metal. The amber indicator sits above each pod.
            C = A([cx * hand, y, z - 0.096])

            def light(centre, r, finish):
                u, v = grid(self.n, 4 if not self.low else 2)
                a = 2 * pi * u
                radial = coords(np.cos(a), np.sin(a), 0.0)
                self.surface(
                    "light_pods",
                    centre + r * radial * (1.11 - 0.17 * v)[..., None] + coords(0, 0, -0.132 + v * 0.157),
                    finish,
                    radial,
                )
                t = np.linspace(0, 2 * pi, self.n + 1)
                self.pipe(
                    "light_trim",
                    centre + coords(r * 0.947 * np.cos(t), r * 0.947 * np.sin(t), 0.026),
                    0.013,
                    "steel",
                )
                self.disk(
                    "lights",
                    centre + [0, 0, 0.026],
                    [r * 0.953, 0, 0],
                    [0, r * 0.953, 0],
                    "head",
                    self.n,
                    0.019,
                )

            light(C, 0.124, "paint")
            if self.has_fog:
                light(A([hand * 0.386, 0.545, z - 0.093]), 0.074, "steel")
            H = float(self.upper(0.32)) - 0.022
            self.box("indicator", [cx * hand, H, z - 0.313], [0.06, 0.053, 0.125], "amber")
            self.lamps["front"] = (cx, y, z - 0.050)
            self.lamps["front_turn"] = (cx, H, z - 0.247)

    def rear(self):
        z = -self.z
        y = 0.638 if not self.open else 0.65
        half = 0.046 if not self.open else 0.056
        h = 0.119 if not self.open else 0.146
        width = 0.714 if not self.open else 0.731
        for hand in [-1, 1]:
            u, v = grid(4, 5 if self.low else 10)
            x = half * (2 * u - 1) * np.maximum(0.44, 1 - 0.57 * (2 * v - 1) ** 6)
            g = coords(
                hand * width + x,
                y + h * (2 * v - 1),
                z + 0.089 + 0.028 * (2 * v - 1) ** 2 + 0.011 * (2 * u - 1) ** 2,
            )
            self.surface("taillight", g, "red", [0, 0, -1])
            outline = np.concatenate([g[0], g[1:, -1], g[-1, -2::-1], g[-2::-1, 0]])
            self.pipe("taillight", outline, 0.011, "steel")
            self.box("lamp_base", [hand * width, y, z + 0.139], [2.13 * half, h * 1.81, 0.077], "paint")
            self.surface("taillight", g[-3:-1] - [0, 0, 0.003], "amber", [0, 0, -1])
            if not self.low:
                for i in (2, 6, 8):
                    self.pipe("taillight", g[i] - [0, 0, 0.005], 0.005)
        self.lamps["back"] = (width, y - 0.028, z + 0.085)
        self.lamps["back_turn"] = (width, y + 0.067, z + 0.092)
        self.disk("boot_star", [0, 0.813, z + 0.066], [-0.057, 0, 0], [0, 0.057, 0], "star", self.n, 0.003)
        self.pipe(
            "boot_trim",
            coords(np.linspace(-0.551, 0.551, 17), 0.554, z + 0.059 + 0.039 * np.linspace(-1, 1, 17) ** 2),
            0.011,
        )
        self.pipe("boot_trim", coords([-0.104, 0.104], 0.565, z + 0.048), 0.018)
        if not self.low:
            for hand in [-1, 1]:
                s = np.linspace(max(self.ra, self.L - 1.0), self.L - 0.14, 9)
                if self.wagon or self.pick:
                    continue
                self.pipe("boot_seam", self.pt(hand * 0.599, self.upper(s) - 0.010, s), 0.006, "black")
            self.pipe("exhaust", coords(0.433, 0.22, [z + 0.51, z + 0.047]), 0.029, "steel", 12)
            self.disk("exhaust", [0.433, 0.22, z + 0.046], [-0.025, 0, 0], [0, 0.025, 0], "black", 12)

    def build(self):
        self.hull()
        self.cabin()
        self.nose()
        self.rear()
        self.brightwork()
        for sign in (-1, 1):
            self.bumper(sign)
            for i in [0, 1]:
                self.wheel(i, sign)
        return self.parts


def base_shape(k, v, level):
    return Body(k, level == "lod1").build()


def fittings_ini(k, v):
    return []

def construct(k, v, level):
    from refit import refit
    return refit(k, level, base_shape(k, v, level))
