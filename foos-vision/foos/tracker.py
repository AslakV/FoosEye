"""Per-frame tracking on top of the solved table: rods, figures, ball, hands.

Everything is colour + geometry. No trained models.
Angles: 0 = figures hang straight down, + = feet swung towards the goal that rod attacks.
"""
import os
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np
from . import fast
from .table import rod_y
from .goalie import hidden_keeper

THETAS = np.radians(np.arange(-180, 180, 6))
NU = 17                     # bins along the body, 8 mm each
NS = NU * 2 * 4             # x front/back x distance from the figure's middle line
NI = 11                     # light levels: 0 = in shade ... 10 = facing the lamp


class Rod:
    pass


class Tracker:
    pool = ThreadPoolExecutor(max(2, min(3 if fast.ON else 6, (os.cpu_count() or 4) - 1)))
    def __init__(self, cam, prof, samples, bg=None):
        """samples: some frames from the same video, used to learn colours."""
        self.cam, self.prof = cam, prof
        self.ys = np.array([rod_y(i, prof) for i in range(8)])
        self.bg = np.median(np.stack(samples), 0).astype(np.uint8) if bg is None else bg
        self._build_field(samples)
        self._find_lamp()
        self._build_rods()
        for r in self.rods:
            r.shine = r.hidden = r.shape = None
        self._learn_teams(samples)
        self._learn_shine(samples)
        self._build_reach()
        z = np.load(os.path.join(os.path.dirname(__file__), "look.npz"))
        self.set_look({c: (z[c + "_mean"].astype(np.float32), z[c + "_sd"].astype(np.float32)) for c in ("red", "blue")})
        self._learn_reach(samples)
        self.ball = Ball(self)
        self.ball.learn_static(samples)

    # ------------------------------------------------------------- playfield
    def _build_field(self, samples):
        c, p = self.cam, self.prof
        x, y = p["field_width"] / 2, p["field_length"] / 2
        e = np.linspace(-y, y, 12)
        poly = np.r_[c.project(np.c_[np.full(12, -x), e, np.zeros(12)]),
                     c.project(np.c_[np.full(12, x), e[::-1], np.zeros(12)])]
        # area the ball can be seen in, slightly wider than the green
        self.poly = poly
        self.field = np.zeros((c.h, c.w), np.uint8)
        cv2.fillPoly(self.field, [poly.round().astype(np.int32)], 255)
        x0, y0 = np.maximum(poly.min(0).astype(int) - 4, 0)
        x1, y1 = np.minimum(poly.max(0).astype(int) + 4, [c.w, c.h])
        k = max(1, round((x1 - x0) / 450))                   # whole blocks: makes shrinking the picture much faster
        self.roi = (int(x0), int(y0), int(x1 - (x1 - x0) % k), int(y1 - (y1 - y0) % k))
        lab = np.stack([cv2.cvtColor(s, cv2.COLOR_BGR2LAB)[self.field > 0][::37] for s in samples]).reshape(-1, 3)
        self.green = np.median(lab, 0)
        # local colour of the empty field (the lamp makes it uneven): smooth map in Lab
        k = max(1, c.h // 270)
        sm = cv2.resize(cv2.cvtColor(self.bg, cv2.COLOR_BGR2LAB), None, fx=1 / k, fy=1 / k, interpolation=cv2.INTER_AREA).astype(np.float32)
        fm = cv2.resize(self.field, (sm.shape[1], sm.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
        d = np.abs(sm - self.green)
        m = (fm & (d[..., 1] < 7) & (d[..., 2] < 9) & (sm[..., 0] > .5 * self.green[0])).astype(np.float32)
        s = sm.shape[0] / 22
        wt = cv2.GaussianBlur(m, (0, 0), s) + 1e-3
        base = (cv2.GaussianBlur(sm * m[..., None], (0, 0), s) + 1e-3 * self.green.astype(np.float32)) / wt[..., None]
        self.local, self.local_k = base.astype(np.float32), k

    # ------------------------------------------------------------------ lamp
    def _find_lamp(self):
        """Work out the lamp position from the straight shadows of the rods on the playfield."""
        c, p = self.cam, self.prof
        X, Y = np.linspace(-.29, .29, 90), np.arange(-.56, .56, .002)
        G = np.stack(np.meshgrid(X, Y), -1)
        im = cv2.remap(self.bg, c.project(np.concatenate([G, np.zeros(G.shape[:2] + (1,))], -1)).astype(np.float32), None, 1)
        L = np.median(cv2.cvtColor(im, cv2.COLOR_BGR2LAB)[..., 0].astype(np.float32), 1)
        lit = cv2.GaussianBlur(cv2.dilate(L[:, None], np.ones((41, 1))), (0, 0), 20)[:, 0]
        dark = np.clip(1 - cv2.GaussianBlur(L[:, None], (0, 0), 1.5)[:, 0] / lit, 0, .7)
        h, best = p["rod_height"], None
        for Lz in np.arange(.5, 1.8, .04):
            for Ly in np.arange(-.45, .46, .03):   # the lamp hangs over the table
                y = self.ys + (self.ys - Ly) * h / (Lz - h)
                # the rods themselves are seen shifted by the camera; do not count those lines
                seen = self.ys + (self.ys - c.centre[1]) * h / (c.centre[2] - h)
                ok = (np.abs(y) < .55) & (np.abs(y[:, None] - seen[None]).min(1) > .018)
                if ok.sum() < 4:
                    continue
                sc = np.interp(y[ok], Y, dark).mean() - .02 * abs(Lz - 1.0) - .05 * abs(Ly)
                if best is None or sc > best[0]:
                    best = (sc, Ly, Lz, float(np.median(np.interp(y[ok], Y, dark))))
        self.lamp = np.array([0, best[1], best[2]])
        self.shade = float(np.clip(1 - best[3] - .05, .3, .75))   # brightness inside a shadow
        self.band = self.ys + (self.ys - best[1]) * h / (best[2] - h)

    # ------------------------------------------------------------------ rods
    def _build_rods(self):
        c, p = self.cam, self.prof
        self.rods = []
        self.xs = np.linspace(-p["wall_width"] / 2, p["wall_width"] / 2, 324)  # 2 mm steps
        dx = self.xs[1] - self.xs[0]
        for i, spec in enumerate(p["rods"]):
            r = Rod()
            r.i, r.spec, r.y, r.z = i, spec, self.ys[i], p["rod_height"]
            r.forward = -1 if spec["side"] == "L" else 1       # direction along Y it attacks
            n = spec["figures"]
            r.off = (np.arange(n) - (n - 1) / 2) * spec["pitch"]
            r.max_slide = spec["travel"]                       # measured end stops
            # points along the rod axis, on its upper side and lower side
            r.line = np.stack([c.project(np.c_[self.xs, np.full(len(self.xs), r.y), np.full(len(self.xs), r.z + dz)])
                               for dz in (-.007, 0, .007)]).astype(np.float32)
            k = np.zeros(len(self.xs))
            r.coarse = np.arange(-r.max_slide, r.max_slide + 1e-6, dx)
            half = max(1, round(.011 / dx))
            r.comb = np.stack([sum(((np.abs(self.xs - (s + o)) <= half * dx).astype(np.float32) for o in r.off), k * 0)
                               for s in r.coarse]).astype(np.float32)
            r.comb /= np.maximum(r.comb.sum(1, keepdims=True), r.comb.sum(1).max())
            self._templates(r)
            r.foot = np.zeros(n)                               # each foot's own fixed distance from where it should be
            r.feet = [deque(maxlen=80) for _ in range(n)]      # latest measurements of it
            self._synth(r)
            r.slide = r.theta = r.good = r.still = None
            r.known = False
            r.turn = r.omega = r.aconf = r.conf = r.fit = 0.0
            # hanging straight down is common, everything else possible
            deg = np.degrees(THETAS)
            r.prior = .03 * np.log(.35 / 60 + .65 * np.exp(-.5 * ((deg - 3) / 24) ** 2) / 10)
            self.rods.append(r)

    def _templates(self, r):
        """What a rod looks like along its axis at every slide: shirts of 35 mm, with nothing beside them.
        Both edges count, so the middle is right even when the head or a number covers a part of the shirt."""
        soft = lambda x, lo, hi: np.clip((x - lo) / .0022 + .5, 0, 1) * np.clip((hi - x) / .0022 + .5, 0, 1)
        r.slides = np.arange(-r.max_slide - .004, r.max_slide + .0041, .001)
        sg = -1 if r.spec["side"] == "L" else 1
        outer = r.off.min() if sg < 0 else r.off.max()
        r.tc, r.th = np.zeros((2, len(r.slides), len(self.xs)), np.float32)
        for c in r.off:
            d = self.xs[None] - r.slides[:, None] - c
            a = np.abs(d)
            on = soft(a, -1, .018) * np.where(a < .008, .3, 1)
            on /= on.sum(1, keepdims=True)
            off = soft(a, .0205, .028)
            r.tc += on - .8 * off / np.maximum(off.sum(1, keepdims=True), 1e-6)
            if c == outer and len(r.off) > 1:                  # the rubber stop sits there and hides the rod too
                off = off * (d * sg < 0)
            r.th += on - .8 * off / np.maximum(off.sum(1, keepdims=True), 1e-6)
        r.tc *= 20 / len(r.off)
        r.th *= 12 / len(r.off)

    # Figure as stacked boxes: (from, to along the body, half depth, half width, part)
    FIELD, TEAM, WHITE, HEAD, SOLE = 0, 1, 2, 3, 4
    PARTS = [(.016, .038, .011, .0095, 3), (.000, .016, .012, .0165, 1), (-.013, .000, .012, .0140, 1),
             (-.048, -.013, .009, .0125, 2), (-.069, -.048, .008, .0090, 1), (-.092, -.069, .011, .0095, 4)]
    FOOT = .0805                                                   # middle of the boot, along the leg
    XO = np.array([-.021, -.0125, -.006, 0, .006, .0125, .021])      # sampled columns across a figure

    def _synth(self, r):
        """What should the camera see around one figure, for every angle? Ray test in side view,
        repeated for a few columns across the figure's width."""
        d = self.cam.centre[1:] - np.array([r.y, r.z])
        d /= np.linalg.norm(d)                              # towards the camera, in the (Y, Z) plane
        va = np.array([d[1], -d[0]])                        # across the view
        if va[1] < 0:
            va = -va
        v = np.arange(-.105, .1051, .005)
        w = np.arange(.10, -.1001, -.002)                   # depth, nearest to the camera first
        r.d, r.va, r.v = d, va, v
        rel = v[:, None, None] * va + w[None, :, None] * d
        T, V, X = len(THETAS), len(v), len(self.XO)
        r.part = np.zeros((T, V, X), np.int8)
        r.surf = np.full((T, V, X), -1, np.int32)
        r.hit = np.zeros((T, V, X, 2))
        r.ill = np.zeros((T, V, X), np.int32)
        r.leg = np.zeros((T, V, X), np.float32)              # 0 at the rod, 1 at the foot
        lamp = self.lamp[1:] - np.array([r.y, r.z])
        lamp /= np.linalg.norm(lamp)
        steps = np.arange(.006, .15, .004)
        for k, th in enumerate(THETAS):
            foot = np.array([r.forward * np.sin(th), -np.cos(th)])
            front = np.array([foot[1], -foot[0]]) * r.forward
            u, side = -(rel @ foot), rel @ front
            sf = np.clip(((u + .092) / .008).astype(int), 0, NU - 1) * 2 + (side > 0)
            for xi, x in enumerate(self.XO):
                c = np.zeros(u.shape, np.int8)
                for lo, hi, dep, wid, z in self.PARTS:
                    if abs(x) <= wid:
                        c[(u >= lo) & (u < hi) & (np.abs(side) <= dep)] = z
                any_, first = (c > 0).any(1), (c > 0).argmax(1)
                j = np.where(any_, first, len(w) // 2)
                n = np.arange(V)
                r.part[k, :, xi] = np.where(any_, c[n, j], 0)
                r.surf[k, :, xi] = np.where(any_, sf[n, j] * 4 + min(abs(xi - X // 2), 3), -1)
                r.hit[k, :, xi] = np.array([r.y, r.z]) + rel[n, j]
                r.leg[k, :, xi] = np.where(any_, np.clip(-u[n, j] / self.FOOT, 0, 1.1), 0)
                # light on that spot: angle to the lamp, and is the figure itself in the way?
                hu, hs, hp = u[n, j], side[n, j], c[n, j]
                nu, ns = np.zeros(V), np.sign(hs)
                for lo, hi, dep, wid, z in self.PARTS:
                    m = (hu >= lo) & (hu < hi) & (hp > 0)
                    if z in (3, 4):                              # head and boot are rounded
                        nu[m] = (hu[m] - (lo + hi) / 2) / ((hi - lo) / 2) ** 2
                        ns[m] = hs[m] / dep ** 2
                    elif hi == .016:                             # top of the shoulders
                        nu[m] = np.clip((hu[m] - .006) / .01, 0, 1)
                nn = nu[:, None] * -foot + ns[:, None] * front
                nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-9
                lit = np.clip(nn @ lamp, 0, 1)
                q = rel[n, j][:, None] + steps[:, None] * lamp
                qu, qs = -(q @ foot), np.abs(q @ front)
                block = np.zeros(V)
                for lo, hi, dep, wid, z in self.PARTS:
                    if abs(x) <= wid:
                        block = np.maximum(block, ((qu >= lo) & (qu < hi) & (qs <= dep)).mean(1) * len(steps) / 3)
                lit *= 1 - np.clip(block, 0, 1)
                r.ill[k, :, xi] = np.round(lit * (NI - 1))
        r.cam = (r.hit @ self.cam.R[:, 1:].T + self.cam.t).astype(np.float32)      # camera coordinates without the part from x
        # --- shadows: field point behind every sample, and what the lamp ray to it passes through
        C, Lp = self.cam.centre, self.lamp
        yz = np.array([r.y, r.z]) + v[:, None] * va
        r.kx = C[2] / (C[2] - yz[:, 1])                      # perspective factor down to the playfield
        gy = C[1] + (yz[:, 0] - C[1]) * r.kx
        r.gy = gy
        t = np.linspace(.0, .22, 90)                         # steps along the ray to the lamp
        ray = np.stack([gy[:, None] + t * (Lp[1] - gy[:, None]), np.broadcast_to(t * Lp[2], (V, len(t)))], -1) - np.array([r.y, r.z])
        r.sh_w, r.sh_t = np.zeros((T, V)), np.zeros((T, V))
        for k, th in enumerate(THETAS):
            foot = np.array([r.forward * np.sin(th), -np.cos(th)])
            u, side = -(ray @ foot), ray @ np.array([foot[1], -foot[0]])
            c = np.zeros(u.shape)
            for lo, hi, dep, wid, z in self.PARTS:
                c = np.maximum(c, np.where((u >= lo) & (u < hi) & (np.abs(side) <= dep), wid, 0))
            j = c.argmax(1)
            r.sh_w[k], r.sh_t[k] = c[np.arange(V), j], t[j]
        dip = (1 - self.shade) * np.exp(-.5 * ((gy[:, None] - self.band[None]) / .009) ** 2).max(1)
        r.lit = (1 - dip).astype(np.float32)                 # brightness with only the rods' shadows
        ok = r.hit[..., 1] > -.012
        if r.i == 0:   # the goal and end wall are behind this one, so "field" samples say little
            ok = ok & (r.part > 0)
        # things hidden behind the end wall next to the camera
        C = self.cam.centre
        k = (-self.prof["field_length"] / 2 - r.hit[..., 0]) / (C[1] - r.hit[..., 0] - 1e-9)
        ok = ok & ~((k > 0) & (k < 1) & (r.hit[..., 1] + k * (C[2] - r.hit[..., 1]) < .118))
        r.w = ok.astype(np.float32) * np.array([.7, 1, 1, 1, 1, 1, .7], np.float32)

    def _axis_colour(self, frame, r):
        """Along the rod: how red, how blue, and how much of the shiny rod is hidden."""
        v = cv2.remap(frame, r.line, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        lab = cv2.cvtColor(v, cv2.COLOR_BGR2LAB).astype(np.float32)
        m = lab.mean(0)
        red, blue = m[:, 1] - 132, 124 - m[:, 2]
        shine = r.bright = lab[..., 0].max(0)
        r.hidden = None if getattr(r, "shine", None) is None else np.clip(1.25 * (r.shine - shine) / r.shine - .15, 0, .6) / .6
        return red, blue, shine

    def _learn_shine(self, samples):
        for r in self.rods:
            q = np.stack([self._axis_colour(f, r)[2] for f in samples])
            r.shine = np.maximum(cv2.GaussianBlur(np.percentile(q, 80, 0)[None].astype(np.float32), (0, 0), 6)[0], 60)
        # how colourful are the shirts here?
        self.vivid = {}
        for k, c in enumerate(("red", "blue")):
            v = []
            for r in self.rods:
                if r.colour == c:
                    n = max(3, int(len(r.off) * .0175 / (self.xs[1] - self.xs[0])))
                    v += [np.sort(self._axis_colour(f, r)[k])[-n] for f in samples]
            self.vivid[c] = float(np.clip(1.1 * np.median(v), 8 if c == "red" else 5, 60))

    def _slide(self, sig, r):
        """How well does every possible slide fit? sig: how red or blue the rod line is"""
        return r.tc @ np.clip(sig / self.vivid[r.colour], 0, 1).astype(np.float32) + r.th @ r.hidden.astype(np.float32)

    def _learn_teams(self, samples):
        tot = np.zeros((8, 2))
        for f in samples:
            for r in self.rods:
                red, blue = self._axis_colour(f, r)[:2]
                for k, sig in enumerate((np.clip(red - 4, 0, 45), np.clip(blue, 0, 30) * 1.5)):
                    tot[r.i, k] += (r.comb @ sig - sig.mean()).max()
        left = [r.i for r in self.rods if r.spec["side"] == "L"]
        right = [r.i for r in self.rods if r.spec["side"] == "R"]
        lr = tot[left, 0].sum() + tot[right, 1].sum()
        rl = tot[left, 1].sum() + tot[right, 0].sum()
        self.team = {"L": "red" if lr > rl else "blue", "R": "blue" if lr > rl else "red"}
        self.team_margin = float(max(lr, rl) / max(min(lr, rl), 1.0))
        for r in self.rods:
            r.colour = self.team[r.spec["side"]]

    # ---- appearance: mean and spread of (brightness, red-green, yellow-blue) relative to the
    #      empty field next to it, for each body position and rod angle
    SCALE = np.array([25., 1., 1.], np.float32)

    STILL = 2.0                                                    # grey levels: less than this is only noise

    def _where(self, r, slide, sl):
        """Where in the picture is every sampled point of a rod's figures, at the angles sl?"""
        x = ((slide + r.off)[:, None, None, None] + self.XO + r.foot[:, None, None, None] * r.leg[sl]).astype(np.float32)
        # Camera.project written out: only x changes from picture to picture
        c, q = self.cam, r.cam[sl]
        d = 1 / (c.R[2, 0].astype(np.float32) * x + q[..., 2])
        u, v = (c.R[0, 0].astype(np.float32) * x + q[..., 0]) * d, (c.R[1, 0].astype(np.float32) * x + q[..., 1]) * d
        f = np.float32(c.f) * (1 + np.float32(c.k1) * (u * u + v * v))
        return np.stack([u * f + np.float32(c.w / 2), v * f + np.float32(c.h / 2)], -1)

    def _features(self, frame, r, slide, th=None):
        T, V, X = (r.hit if th is None else r.hit[th]).shape[:3]
        uv = self._where(r, slide, slice(None) if th is None else th).reshape(-1, V * X, 2)
        k = self.blur_k
        px = cv2.remap(frame if k is None else k, uv, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        lab = cv2.cvtColor(px, cv2.COLOR_BGR2LAB).astype(np.float32)
        loc = cv2.remap(self.local, (uv - self.local_k / 2) / self.local_k, None, 1, borderMode=cv2.BORDER_REPLICATE)
        x = lab - loc
        x[..., 0] = lab[..., 0] / np.maximum(loc[..., 0], 30)
        return (x * self.SCALE).reshape(len(r.off), T, V, X, 3)
    blur_k = None

    def set_look(self, look):
        self.look = look
        for r in self.rods:
            m, sd = look[r.colour]
            q = np.maximum(r.surf, 0)
            r.mean, k = m[r.ill, q], sd[r.ill, q]
            r.isd, r.lognorm = 1 / k, -np.log(k).sum(-1)

    def _angles(self, frame, r, slide, x=None, th=None):
        """How well does the picture fit a figure at every angle? (average log-likelihood)"""
        if fast.ON and x is None:
            return self._angles_fast(frame, r, slide, th)
        x = self._features(frame, r, slide, th) if x is None else x
        s = slice(None) if th is None else th
        body, w = r.surf[s] >= 0, r.w[s]
        lb = -.5 * (((x - r.mean[s]) * r.isd[s]) ** 2).sum(-1) + r.lognorm[s]
        m = self._shadow(r, slide, s)                            # 0 = lit, 1 = in this figure's shadow
        q = r.lit[:, None] * (1 - m) + np.minimum(r.lit[:, None], self.shade) * m
        chroma = -.5 * ((x[..., 1] / 2.2) ** 2 + (x[..., 2] / 2.6) ** 2) - np.log(2.2 * 2.6)
        sq = 2.8 + 2.2 * m + 2 * (1 - r.lit[:, None])
        lf = -.5 * ((x[..., 0] - 25 * q) / sq) ** 2 - np.log(sq)
        lf = np.logaddexp(lf, -.5 * ((x[..., 0] - 17) / 6) ** 2 - np.log(6) - 3.) + chroma    # other shadows
        l = np.logaddexp(np.where(body, lb, lf), -11.5)           # -11.5: anything else (ball, hand, blur)
        per = (l * w).sum((-1, -2)) / w.sum((-1, -2))
        return per.mean(0)

    def _angles_fast(self, frame, r, slide, th=None):
        """The same as _angles, compiled (see fast.py)"""
        q = r.shape
        if q is None:
            q = r.shape = fast.Shape(self, r)
        idx = np.arange(len(THETAS), dtype=np.int64) if th is None else np.ascontiguousarray(th, np.int64)
        xf = (slide + r.off).astype(np.float32)
        uv = fast.where(q, idx, xf, r.foot.astype(np.float32))
        lab = cv2.cvtColor(cv2.remap(frame, uv, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE), cv2.COLOR_BGR2LAB)
        return fast.fit(q, r, idx, xf, lab, uv, self.local, self.local_k)

    def _shadow(self, r, slide, s=slice(None)):
        xf = (slide + r.off)[:, None, None, None]
        Cx = self.cam.centre[0]
        gx = Cx + (xf + self.XO - Cx) * r.kx[:, None]
        t = r.sh_t[s][None, :, :, None]
        dx = np.abs(gx * (1 - t) + t * self.lamp[0] - xf)
        w = r.sh_w[s][None, :, :, None]
        return (np.clip((w + .003 - dx) / .006, 0, 1) * (w > 0)).astype(np.float32)

    F0 = np.array([25., 0, 0], np.float32); F1 = 1 / np.array([3., 1.8, 2.2], np.float32)
    F2 = float(np.log(F1).sum() - .1)
    S0 = np.array([16., 1.5, 0], np.float32); S1 = 1 / np.array([5., 2.5, 3.], np.float32)
    S2 = float(np.log(S1).sum() - 2.0)

    @staticmethod
    def first_look():
        """Starting guess: one paint colour per body part, dimmed by the light level."""
        look = {}
        u = (np.arange(NU) + .5) * .008 - .092
        li = (np.arange(NI) / (NI - 1))[:, None]
        for col, tc in (("red", (16, 40, 20)), ("blue", (13, 6, -20))):
            m = np.zeros((NI, NS, 3), np.float32)
            sd = np.ones_like(m)
            for i, q in enumerate(u):
                if q > .016:
                    v, d = (9, 5, 3), (7, 5, 5)
                elif q > -.013 or -.069 < q <= -.048:
                    v, d = tc, (5, 9, 7)
                elif q > -.048:
                    v, d = (30, 6, 4), (7, 3, 5)
                else:
                    v, d = (22, 6, 2), (8, 4, 5)
                m[:, 8 * i:8 * i + 8] = (np.array(v) * (np.array([.35, .55, .55]) + np.array([.65, .45, .45]) * li))[:, None]
                sd[:, 8 * i:8 * i + 8] = d
            look[col] = (m, sd)
        return look

    @staticmethod
    def fit_look(examples, prior=None, strength=1.5, width=1.3):
        """Measured look from examples [(colour, light levels, surface indices, features)]."""
        prior = prior or Tracker.first_look()
        k = np.arange(NI)
        K = np.maximum(np.exp(-.5 * ((k[:, None] - k[None]) / width) ** 2), .003)
        look = {}
        for c in ("red", "blue"):
            n = np.zeros((NI, NS)); s1 = np.zeros((NI, NS, 3)); s2 = np.zeros_like(s1)
            for col, ill, surf, x in examples:
                if col != c:
                    continue
                ok = surf >= 0
                np.add.at(n, (ill[ok], surf[ok]), 1); np.add.at(s1, (ill[ok], surf[ok]), x[ok]); np.add.at(s2, (ill[ok], surf[ok]), x[ok] ** 2)
            n, s1, s2 = K @ n, np.tensordot(K, s1, 1), np.tensordot(K, s2, 1)
            m0, sd0 = prior[c]
            N = (n + strength)[..., None]
            m = (s1 + strength * m0) / N
            var = (s2 + strength * (sd0 ** 2 + m0 ** 2)) / N - m ** 2
            look[c] = (m.astype(np.float32), np.sqrt(np.maximum(var, np.array([3., 2.2, 2.4]) ** 2)).astype(np.float32))
        return look

    def fine_tune(self, frames, rounds=2, strength=4.0):
        """Adjust the shipped figure colours to this camera and lamp, using clear cases only."""
        prior, feats = self.look, []
        for f in frames:
            for r in self.rods[1:7]:
                sl, conf = self._find_slide(f, r, None)
                if conf > 5:
                    feats.append((r, sl, self._features(f, r, sl).astype(np.float16), f))
        n = np.arange(len(THETAS))
        for _ in range(rounds):
            E = []
            for r, sl, x, f in feats:
                q = self._angles(None, r, sl, x.astype(np.float32)) + r.prior
                j = int(q.argmax())
                d = np.abs(n - j)
                if q[j] - q[np.minimum(d, len(n) - d) > 5].max() < .06:
                    continue
                E += [(r.colour, r.ill[j], r.surf[j], x[k, j].astype(np.float32)) for k in range(len(x))]
            if len(E) < 40:
                return False
            self.set_look(self.fit_look(E, prior=prior, strength=strength))
        for r, sl, x, f in feats:                                # first idea of each foot's own error
            q = self._angles(None, r, sl, x.astype(np.float32)) + r.prior
            r.theta, r.conf, r.omega, r.slide = float(THETAS[int(q.argmax())]), 9.0, 0.0, sl
            self._learn_feet(f, r)
        for r in self.rods:
            r.theta = r.slide = r.still = None
        return True

    def _find_slide(self, frame, r, last):
        sig = self._axis_colour(frame, r)[0 if r.colour == "red" else 1]
        s = self._slide(sig, r)
        q = s if last is None else s - 1.5 * np.minimum(np.abs(r.slides - last) / .05, 1.5)
        k = int(q.argmax())
        x = float(r.slides[k])
        if 0 < k < len(q) - 1:                                   # finer than the 2 mm grid
            a, b, c = q[k - 1], q[k], q[k + 1]
            x += float(np.clip(.5 * (a - c) / (a - 2 * b + c - 1e-9), -.5, .5) * (r.slides[1] - r.slides[0]))
        return x, float(s[k])

    def _track_rod(self, frame, r, full=True):
        """Slide from the shirts along the rod, then the angle. A full search over all angles is
        done now and then (and when in doubt); otherwise only angles near the last one."""
        x, r.conf = self._find_slide(frame, r, r.slide)
        if not full and r.still is not None and abs(x - r.still[0]) < .0008:      # a rod that stands still keeps its angle
            now = cv2.remap(frame, r.still[1], None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            if np.abs(now.astype(np.int16) - r.still[2]).mean() < self.STILL:
                r.omega *= .5
                return
        r.known = r.conf > 3
        if not r.known and r.i == 7:                             # the goal hides him: his rubber stop on the rod is still seen
            y, clear = hidden_keeper(r.bright, self.xs, r.max_slide)
            if clear > .25 * float(np.median(r.bright)):
                r.slide, r.known = y, True
        if r.conf > 3 or r.slide is None:
            r.slide = x
        n = len(THETAS)
        if r.theta is None:
            full = True
        else:
            now = r.theta + np.clip(r.omega, -.7, .7)
            d = np.abs((THETAS - now + np.pi) % (2 * np.pi) - np.pi)
        idx = np.arange(n) if full else np.where(d < np.radians(33))[0]
        q = self._angles(frame, r, r.slide, th=idx) + r.prior[idx]
        if r.theta is not None:
            q = q - .10 * np.minimum(d[idx] / np.radians(60), 1.5)
            if not full and q.max() < r.good - .35:              # got worse: look everywhere
                return self._track_rod(frame, r, True)
        j = int(q.argmax())
        t = THETAS[idx[j]]
        if 0 < j < len(q) - 1 and idx[j + 1] - idx[j - 1] == 2:
            a, b, c = q[j - 1], q[j], q[j + 1]
            t += np.radians(6) * float(np.clip(.5 * (a - c) / (a - 2 * b + c - 1e-6), -.5, .5))
        if full:
            far = np.abs((THETAS[idx] - THETAS[idx[j]] + np.pi) % (2 * np.pi) - np.pi) > np.radians(33)
            r.aconf = float(q[j] - q[far].max())
        r.fit = float(q[j])
        r.good = .97 * r.good + .03 * r.fit if r.good is not None else r.fit
        look = self._where(r, r.slide, slice(idx[j], idx[j] + 1)).reshape(len(r.off), -1, 2)      # to notice when it moves
        r.still = (r.slide, look, cv2.remap(frame, look, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.int16))
        step = 0.0 if r.theta is None else float((t - r.theta + np.pi) % (2 * np.pi) - np.pi)
        r.turn += step
        r.omega = .5 * r.omega + .5 * step
        r.theta = float((t + np.pi) % (2 * np.pi) - np.pi)

    # ------------------------------------------------------------------ feet
    def _boots(self, frame, r, slide, theta):
        """Measure where the boots really are, sideways: a boot is 19 mm wide and has an edge on both sides.
        Returns distance from the expected place (m) and how clear it is, per figure."""
        d, va = r.d, r.va
        c = np.array([r.y + r.forward * self.FOOT * np.sin(theta), r.z - self.FOOT * np.cos(theta)]) + .009 * d     # its near side
        g = np.arange(-32, 33) * .00075
        P = np.empty((len(r.off), 30, 65, 3))
        P[..., 0] = (slide + r.off)[:, None, None] + g
        P[..., 1:] = c + (-g[16:46])[:, None, None] * va
        im = cv2.remap(frame, self.cam.project(P).astype(np.float32).reshape(-1, 65, 2), None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        lab = cv2.cvtColor(cv2.GaussianBlur(im, (5, 1), 1.0), cv2.COLOR_BGR2LAB).astype(np.float32) * np.float32([1, 1.5, 1.5])
        e = np.minimum(np.abs(lab[:, 2:] - lab[:, :-2]).sum(-1), 60).reshape(len(r.off), 30, 63).mean(1)
        x, xs, out = g[1:-1], np.arange(-.014, .0141, .00025), []
        for q in e:
            mid = np.interp(xs, x, q)
            s = np.max([np.minimum(a, b) + .35 * (a + b) for a, b in
                        ((np.interp(xs - w, x, q), np.interp(xs + w, x, q)) for w in (.0088, .0096, .0104))], 0) - .8 * mid - 20 * np.abs(xs)
            j = int(s.argmax())
            out.append((xs[j], s[j] - np.median(s)))
        return np.array(out)

    def _learn_feet(self, frame, r):
        """The figures are fixed to the rod, so each foot's error is always the same: learn it from clear views."""
        if r.theta is None or abs(r.theta) > .87 or abs(r.omega) > .12 or r.conf < 6:
            return
        for k, (x, clear) in enumerate(self._boots(frame, r, r.slide, r.theta)):
            if clear > 8 and abs(x) < .009:
                r.feet[k].append(x)
        n = np.array([len(q) for q in r.feet])
        if n.max() >= 6:
            m = np.array([np.median(q) if len(q) else 0 for q in r.feet])
            whole = np.median(m[n >= 6])                          # a figure seen too seldom gets the error of its rod
            r.foot = (n * m + 6 * whole) / (n + 6)

    # ----------------------------------------------------------- hands / arms
    @staticmethod
    def _skin(bgr):
        """Skin or white glove, 0/1. Saturated handles and red shirts are too colourful to count."""
        lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.int16)
        L, a, b = lab[..., 0], lab[..., 1] - 128, lab[..., 2] - 128
        skin = (L > 78) & (a >= 5) & (a <= 30) & (b >= 2) & (b <= 34) & (a + b > 13) & (b < 2.6 * a + 6)
        glove = (L > 165) & (np.abs(a) < 7) & (np.abs(b) < 12)
        return skin | glove

    def _hand_on(self, frame, r):
        """Is there a hand on this rod's handle? The rod's slide tells exactly where the handle is."""
        sg = -1 if r.spec["side"] == "L" else 1
        start = self.prof["wall_width"] / 2 + .04 + r.spec["handle"] + sg * r.slide
        x = start + np.linspace(-.02, .11, 27)
        dy = np.r_[np.arange(-.048, -.020, .004), np.arange(.022, .050, .004)]
        X, Y = np.meshgrid(sg * x, r.y + dy)
        uv = self.cam.project(np.stack([X, Y, np.full_like(X, r.z)], -1)).astype(np.float32)
        ok = (uv[..., 0] >= 0) & (uv[..., 0] < self.cam.w - 1) & (uv[..., 1] >= 0) & (uv[..., 1] < self.cam.h - 1)
        if ok.mean() < .25:
            return None                                          # outside the picture
        m = (self._skin(cv2.remap(frame, uv, None, 1)) & ok).astype(np.float32)
        col = m.sum(0) / np.maximum(ok.sum(0), 1)
        return float(np.convolve(col, np.ones(10) / 10, "valid").max())

    def _build_reach(self):
        """Small top-down map of the table at rod height, to look for arms over the field."""
        W, L = self.prof["wall_width"] / 2 - .02, self.prof["field_length"] / 2 - .02
        self.rx, self.ry = np.arange(-W, W, .01), np.arange(-L, L, .01)
        X, Y = np.meshgrid(self.rx, self.ry)
        self.reach_uv = self.cam.project(np.stack([X, Y, np.full_like(X, .06)], -1)).astype(np.float32)
        b = cv2.remap(self.bg, self.reach_uv, None, 1)
        self.reach_bg = cv2.cvtColor(b, cv2.COLOR_BGR2LAB).astype(np.int16)
        self.reach_n, self.reach_skip = 0, np.zeros(self.reach_bg.shape[:2], bool)

    def _learn_reach(self, samples):
        """Cells that often look odd without any arm (rod reflections, goal box) are ignored."""
        self.reach_skip = np.zeros(self.reach_bg.shape[:2], bool)
        M = []
        for f in samples:
            for r in self.rods:
                r.slide, _ = self._find_slide(f, r, None)
            M.append(self._reach_mask(f))
        self.reach_skip = cv2.dilate((np.mean(M, 0) > .22).astype(np.uint8), np.ones((3, 3))) > 0
        for r in self.rods:
            r.slide = None

    def _reach_in(self, frame):
        """A large thing over the field that is neither figure, shadow nor ball: hand or sleeve."""
        m = self._reach_mask(frame).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 3)))
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3)))
        n, lb, st, cen = cv2.connectedComponentsWithStats(m)
        if n < 2:
            return None
        i = 1 + int(st[1:, 4].argmax())
        area = int(st[i, 4])                                      # square centimetres
        return dict(area=area, x=float(self.rx[int(cen[i][0])]), y=float(self.ry[int(cen[i][1])])) if area >= 74 else None

    def _reach_mask(self, frame):
        im = cv2.remap(frame, self.reach_uv, None, 1)
        lab = cv2.cvtColor(im, cv2.COLOR_BGR2LAB).astype(np.int16)
        d = np.abs(lab - self.reach_bg)
        g = self.green
        field = (np.abs(lab[..., 1] - g[1]) < 6) & (np.abs(lab[..., 2] - g[2]) < 8)     # field or shadow
        m = ((self._skin(im) & (d.sum(-1) > 25)) | ((d[..., 0] > 45) & ~field)) | (lab[..., 0] < 38)
        for r in self.rods:
            j = np.abs(self.ry - r.y) < .085
            for q in r.off:
                m[np.ix_(j, np.abs(self.rx - r.slide - q) < .027)] = False
        m[self.reach_skip] = False
        return m

    # -------------------------------------------------------------- one frame
    def _one_rod(self, frame, r):
        self._track_rod(frame, r, (self.n + r.i) % 8 == 0)
        if (self.n + r.i) % 12 == 4:
            self._learn_feet(frame, r)

    def step(self, frame, t):
        self.n = getattr(self, "n", -1) + 1
        work = [self.pool.submit(self._one_rod, frame, r) for r in self.rods]
        ball = self.ball.step(frame, t)
        for w in work:
            w.result()
        ball["in_goal"] = self.ball.in_goal(frame)
        # other balls on the field. Close to the edge light wood looks like a ball, so nothing is counted there
        ball["others"] = sum(t - q["t"] < .05 and abs(q["xy"][0]) < .32 and abs(q["xy"][1]) < .54 for q in getattr(self.ball, "beside", []))
        reach = self._reach_in(frame)
        self.reach_n = min(self.reach_n + 1, 5) if reach else max(self.reach_n - 1, 0)
        rods = []
        for r in self.rods:
            h = self._hand_on(frame, r) if (self.n + r.i) % 3 == 0 or not hasattr(r, "hand") else r.hand
            r.hand = h
            rods.append(dict(rod=r.i, name=r.spec["name"], team=r.colour, slide=r.slide, slide_conf=r.conf, known=r.known,
                             feet=(r.slide + r.off + r.foot).tolist(),
                             angle=float(np.degrees(r.theta)), turn=float(np.degrees(r.turn)), fit=r.fit,
                             hand=None if h is None else h > .3))
        return dict(t=t, rods=rods, ball=ball, reach_in=reach if self.reach_n >= 2 else None)


# ---------------------------------------------------------------------- ball
class Ball:
    def __init__(self, tr):
        self.tr = tr
        self.pos, self.vel = None, np.zeros(2)
        self.static, self.maybe = [], None
        self.last_t = None
        self.missing = 0
        p = tr.prof
        self.R = p["ball_diameter"] / 2
        x0, y0, x1, y1 = tr.roi
        lab = cv2.cvtColor(tr.bg[y0:y1, x0:x1], cv2.COLOR_BGR2LAB).astype(np.int16)
        g = tr.green
        ok = ((lab[..., 1] < (g[1] + 128) / 2 + 1) & (lab[..., 2] < g[2] + 12)).astype(np.uint8) * 255
        k = max(3, (x1 - x0) // 16) | 1      # close over rods and figures, but not the wooden ends
        ok = cv2.morphologyEx(ok, cv2.MORPH_OPEN, np.ones((3, 3)))
        ok = cv2.morphologyEx(ok, cv2.MORPH_CLOSE, np.ones((k, k)))
        n, lb, st, _ = cv2.connectedComponentsWithStats(ok)
        ok = (lb == 1 + st[1:, 4].argmax()).astype(np.uint8) * 255
        ok = cv2.erode(ok, np.ones((2 * max(1, (x1 - x0) // 180) + 1,) * 2))   # stay clear of the wood
        self.mask = cv2.bitwise_and(ok, tr.field[y0:y1, x0:x1])
        self.weak = {}
        self.scale = max(1, round((x1 - x0) / 450))
        self.small = cv2.resize(self.mask, None, fx=1 / self.scale, fy=1 / self.scale, interpolation=cv2.INTER_NEAREST)

    def _radius_px(self, xy):
        c = self.tr.cam
        a = c.project(np.array([xy[0] - self.R, xy[1], self.R]))
        b = c.project(np.array([xy[0] + self.R, xy[1], self.R]))
        return np.linalg.norm(b - a) / 2

    def near_edge(self):
        """The Y closest to the camera where a ball in front of the goal can still be seen."""
        x0, y0, x1, y1 = self.tr.roi
        for y in np.arange(-.60, -.2, .005):
            uv = self.tr.cam.project(np.array([[x, y, self.R] for x in (-.08, -.04, 0, .04, .08)])).round().astype(int) - [x0, y0]
            ok = [(0 <= u < self.mask.shape[1]) and (0 <= v < self.mask.shape[0]) and self.mask[v, u] > 0 for u, v in uv]
            if np.mean(ok) > .5:
                return float(y)
        return -.55

    def in_goal(self, frame):
        """Is the ball lying in (or flying into) the far goal box? The near goal cannot be seen."""
        if not hasattr(self, "box"):
            p = self.tr.prof
            X, Y = np.meshgrid(np.arange(-.092, .093, .004), np.arange(p["field_length"] / 2 + .012, p["field_length"] / 2 + .10, .004))
            self.box = self.tr.cam.project(np.stack([X, Y, np.full_like(X, .017)], -1)).astype(np.float32)
            b = cv2.cvtColor(cv2.remap(self.tr.bg, self.box, None, 1), cv2.COLOR_BGR2LAB).astype(np.int16)
            self.box_b, self.box_x = b[..., 2], X
        v = cv2.cvtColor(cv2.remap(frame, self.box, None, 1, borderMode=cv2.BORDER_REPLICATE), cv2.COLOR_BGR2LAB).astype(np.int16)
        m = (v[..., 2] - self.box_b > 14) & (v[..., 2] > 127) & (v[..., 1] < 140) & (v[..., 0] > 70)
        m &= np.abs(self.box_x - (self.tr.rods[0].slide or 0)) > .028      # not the goalkeeper's white shorts
        return bool(m.sum() * .16 > 1.6)                         # square centimetres

    def candidates(self, frame):
        """Yellow, round, and the size a ball must have at that spot on the table."""
        tr, s = self.tr, self.scale
        x0, y0, x1, y1 = tr.roi
        H, W = self.small.shape
        im = cv2.resize(frame[y0:y1, x0:x1], (W, H), interpolation=cv2.INTER_AREA)
        lab = cv2.cvtColor(im, cv2.COLOR_BGR2LAB)
        if not hasattr(self, "loc"):
            gx, gy = np.meshgrid((np.arange(W) + .5) * s + x0, (np.arange(H) + .5) * s + y0)
            k = tr.local_k
            self.loc = cv2.remap(tr.local, ((gx - k / 2) / k).astype(np.float32), ((gy - k / 2) / k).astype(np.float32), 1,
                                 borderMode=cv2.BORDER_REPLICATE)
        y, m = (fast.yellow if fast.ON else self._yellow)(lab, self.loc, self.small)
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((3, 3)))
        n, lb, st, cen = cv2.connectedComponentsWithStats(m)
        out = []
        for i in range(1, n):
            bx, by, bw, bh, area = st[i]
            if area < 3:
                continue
            sub, w = lb[by:by + bh, bx:bx + bw] == i, y[by:by + bh, bx:bx + bw]
            w = w * sub
            gy_, gx_ = np.mgrid[by:by + bh, bx:bx + bw]
            uv = np.array([(w * gx_).sum(), (w * gy_).sum()]) / w.sum() * s + (s - 1) / 2 + [x0, y0]
            xy = tr.cam.to_plane(uv, self.R)
            r = self._radius_px(xy) / s
            full = area / (np.pi * r * r)
            if full < .12 or full > 4.5 or min(bw, bh) > 3 * r or max(bw, bh) > 14 * r:
                continue
            peak = float(np.sort(w[sub])[-max(1, int(.6 * sub.sum())):].mean())
            slim = min(bw, bh) / max(bw, bh)
            score = 2 * min(full, 1) * peak + peak - .5 * max(full - 1.4, 0) - (.4 if full < .35 and slim < .4 else 0)
            out.append((score, xy, full))
        return sorted(out, key=lambda c: -c[0])

    @staticmethod
    def _yellow(lab, loc, mask):
        """Yellow strength 0..1; skin and red shirts are redder, wood is masked out by the background"""
        lab = lab.astype(np.float32)
        db, da = lab[..., 2] - loc[..., 2], lab[..., 1] - loc[..., 1]
        q = lab[..., 0] / np.maximum(loc[..., 0], 30)
        y = np.clip((db - 7) / 14, 0, 1) * np.clip((13 - da) / 5, 0, 1) * np.clip((q - .35) / .2, 0, 1) * (mask > 0)
        return y, (y > .3).astype(np.uint8)

    def learn_static(self, samples):
        """Spots that look like a ball although the ball is somewhere else are part of the scenery.
        (A spot where the ball often lies is not: players like to start a shot from the same place.)"""
        C = [[c for c in self.candidates(f) if c[0] > .5] for f in samples]
        for p in (c[1] for cs in C for c in cs):
            here = [cs for cs in C if any(np.linalg.norm(c[1] - p) < .012 for c in cs)]
            both = sum(any(c[0] > 1.6 and np.linalg.norm(c[1] - p) > .05 for c in cs) for cs in here)
            if len(here) >= max(4, .25 * len(samples)) and (both >= max(3, .3 * len(here)) or len(here) > .85 * len(samples)) \
                    and all(np.linalg.norm(p - s) > .015 for s in self.static):
                self.static.append(p)

    def not_the_other(self, c, t, dt):
        """In practice there can be a second ball on the table, or in a hand above it. What was followed for a while
        beside our ball is not our ball in the moment when ours cannot be seen."""
        self.beside = beside = [k for k in getattr(self, "beside", []) if t - k["t"] <= .25]
        gone, left = [], [q for q in c if q[0] > 1.0 and (self.pos is None or np.linalg.norm(q[1] - self.pos) > .07 or self.missing)]
        for k in beside:
            u = max(t - k["t"], 1e-3)
            near = [q for q in left if np.linalg.norm(q[1] - k["xy"] - k["v"] * u) < .012 + .8 * u]
            if near:
                q = min(near, key=lambda q: np.linalg.norm(q[1] - k["xy"] - k["v"] * u))
                left = [p for p in left if p is not q]
                k["v"] = .6 * k["v"] + .4 * (q[1] - k["xy"]) / u
                k["xy"], k["t"], k["n"] = q[1], t, k["n"] + (self.missing == 0)
                if k["n"] >= 6 and self.missing * dt < .6 and q[0] < getattr(self, "good", 0) + .7:
                    gone.append(q)                           # (unless it looks much more like a ball than what we follow)
        if self.pos is not None and self.missing == 0:
            beside += [dict(xy=q[1], v=np.zeros(2), t=t, n=1) for q in left]
        return [q for q in c if not any(q is g for g in gone)]

    def step(self, frame, t):
        c = [q for q in self.candidates(frame) if all(np.linalg.norm(q[1] - s) > .02 for s in self.static)]
        dt = 1 / 30 if self.last_t is None else max(t - self.last_t, 1e-3)
        self.last_t = t
        best = None
        for q in c:                                              # a weak "ball" while the real one is elsewhere is not a ball
            if q[0] < 2.1 and self.pos is not None and self.missing < 5 and np.linalg.norm(q[1] - self.pos) > .06:
                k = tuple(np.round(q[1] / .012).astype(int))
                self.weak[k] = self.weak.get(k, 0) + dt
                if self.weak[k] > 25:
                    self.static.append(q[1])
        c = self.not_the_other(c, t, dt)
        gap = dt * (self.missing + 1)
        if self.pos is not None and gap < .5:
            # where could it be by now? up to ~20 m/s, but most likely close to the prediction
            pred = self.pos + self.vel * min(gap, .12)
            near = []
            for s, xy, f in c:
                d, far = np.linalg.norm(xy - pred), np.linalg.norm(xy - self.pos)
                # a weak signal counts only close to where the ball should be
                if far < .06 + 20 * gap and s > .55 + .85 * min(min(d, far) / .12, 1):
                    near.append((s - .9 * min(d / (.05 + 4 * gap), 1.5), s, xy, f))
            if near:
                b = max(near, key=lambda q: q[0])
                best = (b[1], b[2], b[3])
        if best is not None:
            self.maybe = None
        elif c and c[0][0] > 1.4:
            # seen somewhere else: believe it when it is there again in the next pictures
            m, self.maybe = self.maybe, (t, c[0][1])
            if m and t - m[0] < .15 and np.linalg.norm(c[0][1] - m[1]) < .05 + 15 * (t - m[0]):
                best = c[0]
                self.pos, self.maybe = m[1], None
                self.missing, gap = 0, max(t - m[0], 1e-3)
                self.vel = np.zeros(2)
        if best is None:
            self.missing += 1
            return dict(seen=False, x=None, y=None, vx=0.0, vy=0.0, speed=None,
                        last=None if self.pos is None else self.pos.tolist(), missing=self.missing * dt)
        xy = best[1]
        self.good = .9 * getattr(self, "good", best[0]) + .1 * best[0]
        if self.pos is not None:
            v = (xy - self.pos) / gap
            self.vel = v if gap > 1.5 * dt else .7 * v + .3 * self.vel
        else:
            self.vel = np.zeros(2)
        self.pos, self.missing = xy, 0
        return dict(seen=True, x=float(xy[0]), y=float(xy[1]), vx=float(self.vel[0]), vy=float(self.vel[1]),
                    speed=float(np.linalg.norm(self.vel)), last=xy.tolist(), missing=0.0, visible=float(min(best[2], 1)))
