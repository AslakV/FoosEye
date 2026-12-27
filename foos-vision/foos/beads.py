"""Read the counters behind the goals: 8 point beads (3 other colour + 5 own) and 2 white set beads.

Seen from the team that owns the counter: white beads on the left, then the point beads;
a bead that counts has been pushed to the right end of the wire.
"""
from collections import deque

import cv2
import numpy as np


class BeadReader:
    Y, Z = .67, .15                 # where the wire is (from the table centre / above the playfield)
    X0, PITCH, XR = -.084, .0154, .144     # first point bead at rest, bead size, right end of the wire

    OFF = np.arange(-.030, .0451, .005)     # where to look for the wire, relative to the model (m, down in the picture)

    def __init__(self, cam, teams):
        """teams: {'far': colour of the goalkeeper at the far goal, 'near': ...}"""
        self.cam, self.side = cam, {}
        self.x = np.arange(-.165, .1551, .001)
        self.slack = (-6, -3, 0, 3, 6)                         # a few mm of play on the wire
        for name, s in (("far", 1), ("near", -1)):
            P = np.stack([-s * self.x, np.full_like(self.x, s * self.Y), np.full_like(self.x, self.Z)], -1)
            uv = cam.project(P).astype(np.float32)
            inside = ((uv > 1) & (uv < [cam.w - 2, cam.h - 2])).all(-1)
            if inside.mean() < .8:
                continue                                       # this counter is outside the picture
            own = teams[name]
            self.side[name] = dict(uv=uv, own=own, px=float(np.linalg.norm(uv[-1] - uv[0]) / np.ptp(self.x)),
                                   at=(0.0, 0.0), score=None, reads=0, usual=0.0, lost=0, seen=[deque(maxlen=6) for _ in range(9)])
            self._shape(self.side[name], self.X0, self.PITCH, self.XR)

    def _model(self, x0, pitch, xr):
        """What the wire should look like with 0..8 points: +1 owner's colour, -1 the other team's."""
        n, b = np.mgrid[:9, :8]
        c = np.where(b < 8 - n, x0 + (b + .5) * pitch, xr - (7.5 - b) * pitch)[..., None]
        e = np.clip((pitch / 2 - np.abs(self.x - c)) / .001 + .5, 0, 1)
        return (e * np.where(b >= 3, 1, -1)[..., None]).sum(1).astype(np.float32)

    def _shape(self, s, x0, pitch, xr):
        T, s["dim"], s["m"] = self._model(x0, pitch, xr), (x0, pitch, xr), self.x > x0 - .004
        s["T"] = np.stack([np.roll(T, d, 1) for d in self.slack], 1)[..., s["m"]]          # points, slack, x

    def _measure(self, s):
        """Learn where the beads sit sideways in this picture, and the two ends of the wire."""
        A = np.stack([q for d in s["seen"] for q in d])
        def cost(dx, dl, p):
            m = self.x > self.X0 + dx - .004
            T = self._model(self.X0 + dx, p, self.XR + dx + dl)[:, m]
            return np.abs(A[:, None, m] - T).mean(-1).min(1).mean() + .4 * abs(dx) + 1.0 * abs(dl)
        dx, dl, p = 0.0, 0.0, self.PITCH
        for _ in range(3):
            dx = min(np.arange(-.014, .0141, .001), key=lambda q: cost(q, dl, p))
            dl = min(np.arange(-.006, .0061, .001), key=lambda q: cost(dx, q, p))
            p = min(np.arange(.0146, .0163, .0004), key=lambda q: cost(dx, dl, q))
        self._shape(s, self.X0 + dx, p, self.XR + dx + dl)

    def _strip(self, frame, s, offsets, rows=(-.004, -.002, 0, .002, .004)):
        """Colours along the wire for a list of (left, right) offsets -> offsets, x, Lab"""
        e = np.linspace(0, 1, len(self.x))
        o = np.array(offsets, np.float32)
        dv = (o[:, :1] * (1 - e) + o[:, 1:] * e) * s["px"]
        rows = np.array(rows, np.float32) * s["px"]
        v = s["uv"][None, None, :, 1] + dv[:, None] + rows[None, :, None]
        u = np.broadcast_to(s["uv"][None, None, :, 0], v.shape)
        im = cv2.remap(frame, u.reshape(-1, len(e)).astype(np.float32), v.reshape(-1, len(e)).astype(np.float32), 1)
        lab = cv2.cvtColor(im, cv2.COLOR_BGR2LAB).astype(np.float32).reshape(len(o), len(rows), len(e), 3)
        return np.median(lab, 1) - np.float32([0, 128, 128])

    def _signal(self, v, own):
        """+1 where the wire shows the owner's colour, -1 the other team's, 0 bare wire"""
        red, blue = np.clip((v[..., 1] - 10) / 22, 0, 1), np.clip((-v[..., 2] - 8) / 18, 0, 1)
        return (red - blue) if own == "red" else (blue - red)

    def _find_wire(self, frame, s):
        """The counter lies outside the playfield, where a small error in the table's pose grows:
        look for the height (left and right end) at which the beads fit best, over many readings."""
        o = [(l, r) for l in self.OFF for r in self.OFF if abs(l - r) < .021]
        sig = self._signal(self._strip(frame, s, o), s["own"])[:, s["m"]]
        f = np.array([(1 - np.abs(s["T"] - q).mean(-1)).max() for q in sig])
        f -= [.002 * (abs(l) + abs(l - r)) / .005 for l, r in o]
        if f.max() > .7:
            rate = 1 / (s["reads"] + 1) if s["reads"] < 30 else .25 if s["lost"] > 6 else .03
            s["score"] = f if s["score"] is None else s["score"] + rate * (f - s["score"])
            s["reads"] += 1
            s["at"] = o[int(np.argmax(s["score"]))]

    def read(self, frame):
        out = {}
        for name, s in self.side.items():
            s["calls"] = s.get("calls", 0) + 1
            tune = s["reads"] < 20 or s["calls"] % 8 == 0 or s["lost"] > 6      # lost: the table was pushed
            if tune:
                self._find_wire(frame, s)
            # As long as no bead lies at the far end of the wire, nothing tells how high that end is. So look for a bead
            # there at all heights; if there is one, it lies on the wire and that height counts.
            ends = [r for r in self.OFF if abs(r - s["at"][0]) < .021]
            here = int(np.argmin(np.abs(np.array(ends) - s["at"][1])))
            every = self._signal(self._strip(frame, s, [(s["at"][0], r) for r in ends]), s["own"])
            F = 1 - np.abs(s["T"][None] - every[:, None, None, s["m"]]).mean(-1) - .002 * np.abs(self.slack)
            last = (self.x > s["dim"][2] - s["dim"][1] + .003) & (self.x < s["dim"][2] - .003)
            bead = every[:, last].mean(1) - .02 * np.abs(np.arange(len(ends)) - here)
            k = int(bead.argmax())
            if k != here and not (bead[k] > max(.5, bead[here] + .15) and F[k].max() > F[here].max() - .06):
                k = here
            s["off"] = s.get("off", 0) + 1 if k != here else 0
            if s["off"] >= 5:                                    # again and again better at another height: that is the wire
                s["at"], s["score"], s["off"] = (s["at"][0], ends[k]), None, 0
            f, sig = F[k], every[k]
            s["rest"] = s["dim"][0] + .001 * self.slack[int(np.argmax(f.max(0)))]       # first point bead right now
            f = f.max(1)
            n = int(np.argmax(f))
            s["usual"] = float(f[n]) if not s["usual"] else s["usual"] + (.03 if f[n] > s["usual"] else .001) * (float(f[n]) - s["usual"])
            s["lost"] = s["lost"] + 1 if .55 < f[n] < s["usual"] - .08 else 0
            if s["lost"] > 12 and s["lost"] % 12 == 0:           # height alone does not help: sideways too
                for d in s["seen"]:
                    d.clear()
                s["seen"][n].append(sig)
                self._measure(s)
            elif tune and f[n] > .75:
                s["seen"][n].append(sig)
                if s["reads"] in (5, 10, 20) or s["reads"] % 25 == 0:
                    self._measure(s)
            out[name] = dict(team=s["own"], points=n, fit=float(f[n]), margin=float(f[n] - np.delete(f, n).max()),
                             sets=self._sets(frame, s))
        return out

    def _white(self, frame, s):
        """Where are the two white beads? -> (outer, inner) distance to the first point bead, contrast"""
        v = self._strip(frame, s, [s["at"]], (-.0075, -.0055, .0055, .0075))[0]      # beside the wire: only beads reach here
        x = self.x - s["rest"]
        m = (x > -.066) & (x < .001)
        w = (v[:, 0] - 1.5 * np.hypot(v[:, 1], v[:, 2]))[m]
        x, c = x[m], np.concatenate([[0], np.cumsum(w)])
        bead = c[12:] - c[:-12]                                 # sum over 12 mm
        n, k = len(bead), len(w)
        i, j = np.mgrid[:n, :n]
        inside = bead[i] + bead[j]
        q = np.where(j - i >= 13, inside / 24 - (c[-1] - inside) / (k - 24), -1e9)
        a, b = np.unravel_index(np.argmax(q), q.shape)
        return x[0] + (a + 5.5) * .001, x[0] + (b + 5.5) * .001, float(q[a, b])

    def _sets(self, frame, s):
        """How many of the two white beads have been pushed towards the point beads (0, 1, 2)?"""
        a, b, q = self._white(frame, s)
        if q < 25:
            return None
        return 1 if b - a > .0215 else (2 if (a + b) / 2 > -.027 else 0)
