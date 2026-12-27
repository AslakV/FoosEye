"""A close look at one shot, afterwards, on the pictures around it.

The live tracker looks for a round ball. A hard shot is a long pale streak instead, seen in one to three
pictures. Here the pictures are laid flat (seen from straight above, 2 mm per pixel) and compared with each
other, so that the streak shows up. From that follow the path of the ball, where it changed direction,
where it went into the goal, how it was hit and how fast it was.
"""
from math import erf
import cv2
import numpy as np
from .flight import Flight, Piece
from .moves import lead_up

MM = .002                                # metres per pixel in the flat picture


def even(T):
    """Many recordings repeat a picture now and then, because the camera was a little slower than the video.
    Then the pictures are shown up to one step too early or late, and a ball seems to stop and jump. The camera
    itself takes pictures at an even pace: give them these times back."""
    T = np.asarray(T, float)
    g = np.diff(T)
    m = np.median(g) if len(g) else 0
    late = g > 1.5 * m
    if len(T) < 12 or not 0 < late.mean() < .45 or g.max() > 2.6 * m:
        return T
    k = np.arange(len(T))
    return np.polyval(np.polyfit(k, T, 1), k)


class SlowMo:
    def __init__(self, cam, prof, tracker=None):
        self.cam, self.p, self.tr = cam, prof, tracker
        w, l = prof["wall_width"] / 2 + .03, prof["field_length"] / 2
        box = cam.project(np.array([[x, y, z] for x in (-w, w) for y in (-l - .02, l + .16) for z in (0, .14)]))
        a, b = np.maximum(box.min(0), 0).astype(int), np.minimum(box.max(0) + 1, [cam.w, cam.h]).astype(int)
        self.roi = (int(a[0]), int(a[1]), int(b[0]), int(b[1]))
        self.exposures = [.024] * 12                                            # learned from the streaks (seconds)
        self.R = prof["ball_diameter"] / 2
        self.yg, self.gx = prof["field_length"] / 2, prof["goal_width"] / 2
        self.xw = prof["field_width"] / 2 - self.R
        self.ys = np.array([(3.5 - i) * prof["rod_spacing"] for i in range(8)])
        self.X = np.arange(-.36, .3601, MM)
        self.maps, self.whole = {}, []
        # a ball lying still, as a flat picture: used as a stencil
        q = np.hypot(*np.mgrid[-11:12, -11:12]) * MM
        self.disc = np.clip((self.R - q) / MM + .5, 0, 1).astype(np.float32)

    def cut(self, frame):
        x0, y0, x1, y1 = self.roi
        return frame[y0:y1, x0:x1].copy()

    def flat(self, d):
        """Lookup table for the half of the table the ball is played towards (d = +1 far, -1 near)."""
        if d not in self.maps:
            Y = np.arange(.76, -.50, -MM) if d > 0 else np.arange(.50, -.6, -MM)
            G = np.stack(np.meshgrid(self.X, Y), -1)
            uv = self.cam.project(np.concatenate([G, np.full(G.shape[:2] + (1,), self.R)], -1)).astype(np.float32)
            a, b = cv2.convertMaps(uv - np.float32(self.roi[:2]), None, cv2.CV_16SC2)
            self.maps[d] = (Y, a, b)
        return self.maps[d]

    def yellow(self, frames, d):
        """How much more yellow than the empty table is every spot, in each picture?"""
        Y, a, b = self.flat(d)
        L = np.stack([cv2.cvtColor(cv2.remap(f, a, b, cv2.INTER_LINEAR), cv2.COLOR_BGR2LAB) for f in frames]).astype(np.int16)
        k = max(1, int(.2 * len(frames)))
        b0 = np.partition(L[..., 2], k, axis=0)[k]           # the table without ball: a low value over time
        b0 = np.maximum(b0, int(np.median(L[0][60:-60, 40:-40, 2])) - 1)       # and never less than the green: a blue
        #                                                      shirt moving away does not make a spot yellow
        a0 = np.partition(L[..., 1], k, axis=0)[k]
        s = np.clip(L[..., 2] - b0, 0, 60).astype(np.float32) * np.clip((13 - (L[..., 1] - a0)) / 5, 0, 1).astype(np.float32)
        return Y, s, L

    def ball_yellow(self, S, Y, st):
        """How much yellow does one whole ball give? Learned from balls the live tracker saw clearly."""
        for s, b in zip(S, st):
            if b["seen"] and b.get("visible", 0) > .8 and np.abs(self.ys - b["y"]).min() > .035:
                i, j = int((Y[0] - b["y"]) / MM), int((b["x"] - self.X[0]) / MM)
                if 13 < i < len(Y) - 13 and 13 < j < len(self.X) - 13:
                    self.whole.append(float(s[i - 13:i + 14, j - 13:j + 14].sum()))
        self.whole = self.whole[-400:]
        return max(float(np.percentile(self.whole, 70)), 4000.0) if len(self.whole) > 5 else 9000.0

    def onto(self, P):
        """Where does a point (x, y, z) above the table appear in the flat picture? -> x, y"""
        P = np.asarray(P, float)
        C = self.cam.centre
        k = (C[2] - self.R) / (C[2] - P[..., 2])
        return C[:2] + (P[..., :2] - C[:2]) * k[..., None]

    def hide_figures(self, s, Y, rods):
        """Legs and faces are slightly yellow too: turn the signal down where the figures are.
        rods: per rod (y, positions of the bodies, of the feet, angle in radians, forward direction)"""
        m = self.figures(np.zeros(s.shape, np.uint8), Y, rods, 13)
        return s * (1 - .7 / 255 * m) * self.inside(Y)

    def figures(self, m, Y, rods, width):
        """Draw the figures as thick lines from foot to head into the flat picture m"""
        f, h, z = self.p["foot_length"], self.p["head_length"], self.p["rod_height"]
        for y, xs, feet, th, fw in rods:
            for x, foot in zip(xs, feet):
                a, b = self.onto([[foot, y + fw * f * np.sin(th), z - f * np.cos(th)], [x, y - fw * h * np.sin(th), z + h * np.cos(th)]])
                q = [(int((p[0] - self.X[0]) / MM * 8), int((Y[0] - p[1]) / MM * 8)) for p in (a, b)]
                cv2.line(m, q[0], q[1], 255, width, cv2.LINE_AA, 3)
        return m

    def inside(self, Y):
        """1 where a ball can be: on the field, or in the goal box."""
        x, y = np.meshgrid(self.X, Y)
        return (((np.abs(x) < self.xw + .02) & (np.abs(y) < self.yg - .002)) | (np.abs(x) < self.gx + .004)).astype(np.float32)

    # ------------------------------------------------------------ streaks
    def covered(self, L, rest, Y, rods):
        """Where is something else in front of the table (figures, hands)? An edge of the ball's trail next to that
        is no real edge: the trail goes on underneath. L: flat picture, rest: the empty table."""
        D = L - rest
        m = ((D[..., 1] > 7) | (D[..., 2] < -6) | ((D[..., 0] > 16) & (D[..., 2] < 5)) | (D[..., 0] < -55)).astype(np.uint8) * 255
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        self.figures(m, Y, rods, 9)
        return cv2.blur(m, (5, 5))

    def blobs(self, s, Y, m0, cover=None):
        """Yellow things in one picture that could be the ball, round or drawn out into a streak.
        m0: how much yellow one whole ball gives. Returns dicts with the ball's place at the start and end
        of the exposure (a, b; which is which is not known yet)."""
        th = max(4.0, .10 * m0 / self.disc.sum())
        q = cv2.blur(s, (5, 5))
        m = (q > th).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((13, 3)))         # a rod may cut the streak in two
        n, lb, st, _ = cv2.connectedComponentsWithStats(m)
        r2 = (self.R / MM) ** 2 / 4
        out = []
        for i in range(1, n):
            x, y, w, h, area = st[i]
            if area < 45 or w > 120 or h > 260:
                continue
            v = s[y:y + h, x:x + w] * (lb[y:y + h, x:x + w] == i)
            M = float(v.sum())
            if not .08 * m0 < M < 3 * m0:
                continue
            gy, gx = np.mgrid[y:y + h, x:x + w]
            c = np.array([(v * gx).sum(), (v * gy).sum()]) / M
            dx, dy = gx - c[0], gy - c[1]
            C = np.array([[(v * dx * dx).sum(), (v * dx * dy).sum()], [0, (v * dy * dy).sum()]]) / M
            C[1, 0] = C[0, 1]
            l, U = np.linalg.eigh(C)
            run = float(np.sqrt(max(12 * (l[1] - r2), 0)))                 # how far the ball moved during the exposure
            wide = float(np.sqrt(l[0] / r2))
            u = U[:, 1]
            pos = lambda p: np.array([self.X[0] + p[0] * MM, Y[0] - p[1] * MM])
            cen, a, b = pos(c), pos(c - u * run / 2), pos(c + u * run / 2)
            z = q[y:y + h, x:x + w] * (lb[y:y + h, x:x + w] == i)
            z = z > .45 * np.percentile(z[z > th], 85) if (z > th).any() else z > 0
            edge = []
            for ax in (1, 0):                                              # both edges, on lines across the table, then along it
                k = np.where(z.sum(ax) * MM > .25 * self.R)[0]
                lo = z.argmax(ax)[k]
                hi = z.shape[ax] - 1 - (z[:, ::-1] if ax else z[::-1]).argmax(ax)[k]
                if ax:                                                     # position along, lower edge, upper edge (metres), free edges?
                    f = (1, 1) if cover is None else (cover[y + k, np.maximum(x + lo - 5, 0)] < 100, cover[y + k, np.minimum(x + hi + 5, s.shape[1] - 1)] < 100)
                    edge.append(np.stack([Y[0] - (y + k) * MM, self.X[0] + (x + lo - .5) * MM, self.X[0] + (x + hi + .5) * MM, f[0] * np.ones(len(k)), f[1] * np.ones(len(k))], 1))
                else:
                    f = (1, 1) if cover is None else (cover[np.minimum(y + hi + 5, s.shape[0] - 1), x + k] < 100, cover[np.maximum(y + lo - 5, 0), x + k] < 100)
                    edge.append(np.stack([self.X[0] + (x + k) * MM, Y[0] - (y + hi + .5) * MM, Y[0] - (y + lo - .5) * MM, f[0] * np.ones(len(k)), f[1] * np.ones(len(k))], 1))
            if not .35 < wide < 2.2:
                continue
            good = np.exp(-.5 * (np.log(M / m0) / (.55 if M > m0 else .8)) ** 2) * np.exp(-.5 * (np.log(wide) / .45) ** 2)
            q1 = dict(c=cen, a=a, b=b, edge=edge, run=run * MM, wide=wide, mass=M / m0, q=float(good))
            out.append(self.whole_ball(q1) if cover is not None else q1)
        return sorted(out, key=lambda k: -k["q"])[:8]

    HALF = .95                                                             # visible half width of a trail, in ball radii

    def whole_ball(self, b):
        """A figure in front hides a part of the ball or its trail, so the middle of what is left is not the middle
        of the ball. Its free edges tell where the ball really was."""
        R = self.R
        if b["run"] > .035:                                                # a trail: straight, one ball wide
            u = (b["b"] - b["a"]) / b["run"]
            ax = 0 if abs(u[1]) > .55 else 1
            E, k = b["edge"][ax], 1 - ax
            g = u[ax] / u[k]
            w = self.HALF * R * np.hypot(1, g)
            lo, hi = E[:, 3] > 0, E[:, 4] > 0
            use = (lo | hi) & (np.abs(E[:, 0] - b["c"][k]) < b["run"] * abs(u[k]) / 2 + .004)          # not the round ends
            if use.sum() < 6 or (lo & hi)[use].mean() > .9:
                return b
            lo, hi, E = lo[use], hi[use], E[use]
            both = lo & hi & (np.abs(E[:, 2] - E[:, 1] - 2 * w) < .010)
            m = np.where(both, (E[:, 1] + E[:, 2]) / 2, np.where(lo, E[:, 1] + w, E[:, 2] - w))
            move = float(np.median(m - (b["c"][ax] + g * (E[:, 0] - b["c"][k]))))
            if abs(move) > .016:
                return b
            s = np.zeros(2)
            s[ax] = move
            return dict(b, c=b["c"] + s, a=b["a"] + s, b=b["b"] + s, moved=move)
        P = []                                                             # round: a circle through its free edges
        for ax in (0, 1):
            E = b["edge"][ax]
            for col, f in ((1, 3), (2, 4)):
                q = E[E[:, f] > 0]
                p = np.zeros((len(q), 2))
                p[:, 1 - ax], p[:, ax] = q[:, 0], q[:, col]
                P.append(p)
        P = np.concatenate(P)
        if len(P) < 10:
            return b
        c, r = b["c"].copy(), R * .97 + b["run"] / 4
        for _ in range(8):
            D = P - c
            n = np.hypot(*D.T) + 1e-9
            e = n - r
            w = 1 / (1 + (e / .003) ** 2)
            J = -D / n[:, None]
            A = (J * w[:, None]).T @ J + np.eye(2) * 1.0
            c = c - np.linalg.solve(A, (J * w[:, None]).T @ e)
        s = c - b["c"]
        if np.hypot(*s) > .016:
            return b
        return dict(b, c=c, a=b["a"] + s, b=b["b"] + s, moved=float(np.hypot(*s)))

    def chain(self, T, B, near):
        """The most sensible sequence of blobs: one ball that is followed through all pictures.
        near: (x, y) where the live tracker had the ball around the start."""
        N = [None] + [(i, b) for i, bs in enumerate(B) for b in bs if b["q"] > .12]
        best, prev = [0.0] * len(N), [0] * len(N)
        for j in range(1, len(N)):
            i, b = N[j]
            far = float(np.hypot(*(b["c"] - near)))
            best[j] = b["q"] - 12 * max(far - .05, 0) - .02 * i          # it starts at the rod that has it
            for k in range(1, j):
                h, a = N[k]
                if h >= i or i - h > 9:
                    continue
                dt = T[i] - T[h]
                D = b["c"] - a["c"]
                dist = float(np.hypot(*D))
                v = dist / dt
                if v > 24:
                    continue
                if dist < .004 and abs(a["run"] - b["run"]) < .01 and b["run"] > .03:       # the same picture sent twice
                    if best[k] > best[j]:
                        best[j], prev[j] = best[k], k
                    continue
                cost = .1 * (i - h - 1)
                if b["run"] > .035 and dist > .02:                         # a streak points along the way it moved
                    u = (b["b"] - b["a"]) / b["run"]
                    cost += 3.0 * float(1 - abs(u @ D) / dist)
                r = max(a["run"], b["run"])
                cost += .25 * min(max(v - 3 - 60 * r, 0), 8)               # fast but round, or
                cost += .25 * min(max(r - .03 - 2.2 * dist, 0) / .02, 4)   # drawn out but hardly moving: not the ball
                if prev[k]:
                    E = a["c"] - N[prev[k]][1]["c"]
                    e = np.hypot(*E)
                    if e > .02 and dist > .02:
                        cost += .25 * (1 - float(E @ D) / e / dist)        # turns happen, but not all the time
                w = best[k] + b["q"] - cost
                if w > best[j]:
                    best[j], prev[j] = w, k
        j = int(np.argmax(best))
        out = []
        while j:
            i, b = N[j]
            out.append(dict(b, t=T[i], i=i))
            j = prev[j]
        out = out[::-1]
        keep = out[:1]                                                     # the same picture twice says nothing new
        for b in out[1:]:
            if np.hypot(*(b["c"] - keep[-1]["c"])) < .008 and min(b["run"], keep[-1]["run"]) > .035:
                continue                                                   # a streak cannot be in the same place twice
            if np.hypot(*(b["c"] - keep[-1]["c"])) > .004 or abs(b["run"] - keep[-1]["run"]) > .01 or b["t"] - keep[-1]["t"] > .045:
                keep.append(b)
        return keep

    def fill(self, ch, h, T, B):
        """Just after the hit the foot often covers most of the ball, so its trail is weak there. Take it all the
        same if it lies on the line that the ball followed later."""
        if h is None or h + 1 >= len(ch):
            return ch
        a, c = ch[h], ch[h + 1]
        if c["i"] - a["i"] < 2:
            return ch
        if c["run"] > .05:
            u = (c["b"] - c["a"]) / c["run"]
        elif h + 2 < len(ch) and np.hypot(*(ch[h + 2]["c"] - c["c"])) > .04:
            u = ch[h + 2]["c"] - c["c"]
            u = u / np.hypot(*u)
        else:
            return ch
        new = []
        for i in range(a["i"] + 1, c["i"]):
            best = None
            for b in B[i]:
                D = c["c"] - b["c"]
                off = abs(D @ np.array([-u[1], u[0]]))
                far, dt = abs(D @ u), T[c["i"]] - T[i]
                if .02 < b["q"] and off < .012 and far > .02 and far / dt < 20 and abs(b["c"][1] - a["c"][1]) + abs(c["c"][1] - b["c"][1]) < abs(c["c"][1] - a["c"][1]) + .02 and np.hypot(*(b["c"] - a["c"])) > .015:
                    if best is None or off < best[0]:
                        best = (off, b)
            if best:
                new.append(dict(best[1], t=T[i], i=i))
        return ch[:h + 1] + new + ch[h + 1:]

    def hit(self, ch, rod, d, t):
        """Index in the chain of the last picture before the rod hit the ball away, near time t."""
        y0, best = self.ys[rod], None
        for k in range(len(ch) - 1):
            a, b = ch[k], ch[k + 1]
            if abs(a["c"][1] - y0) > .115 or abs(a["t"] - t) > .3:
                continue
            f = (b["c"][1] - a["c"][1]) * d / (b["t"] - a["t"])
            before = 0.0 if k == 0 else (a["c"][1] - ch[k - 1]["c"][1]) * d / (a["t"] - ch[k - 1]["t"])
            far = max((q["c"][1] - y0) * d for q in ch[k + 1:k + 6])
            s = min(f, 6) - max(before, 0) + 2 * (far > .10) - 8 * abs(a["t"] - t)
            if f > .5 and far > .06 and (best is None or s > best[0]):
                best = (s, k)
        return None if best is None else best[1]

    # ------------------------------------------------------------ from streaks to a path
    @staticmethod
    def _line(Q):
        """Best straight line through points (x, y, weight) -> a point on it, its direction"""
        Q = np.asarray(Q, float)
        w = Q[:, 2] / Q[:, 2].sum()
        c = w @ Q[:, :2]
        q = Q[:, :2] - c
        u = np.linalg.eigh((q * w[:, None]).T @ q)[1][:, 1]
        return c, (u if u @ (Q[-1, :2] - Q[0, :2]) >= 0 else -u)

    @staticmethod
    def _cross(l, m):
        """Where do two lines (point, direction) meet?"""
        A = np.array([l[1], -m[1]]).T
        if abs(np.linalg.det(A)) < .06:                                    # nearly the same direction
            return None
        return l[0] + l[1] * np.linalg.solve(A, m[0] - l[0])[0]

    def _sharpen(self, line, blobs):
        """Direction and place of a straight piece from both edges of the trail. Figures and rods can hide a
        part of the trail, so an edge may lie too far in, but never outside the band the ball followed."""
        c, u = line
        ax = 0 if abs(u[1]) > .55 else 1                                   # mostly along the table: lines across it
        M = [b["edge"][ax] for b in blobs if len(b["edge"][ax]) >= 4]
        if not M:
            return line
        E = np.concatenate(M)
        if np.ptp(E[:, 0]) < .05:
            return line
        m, k = E[:, 0].mean(), 1 - ax
        g0 = u[ax] / u[k]
        best = None
        for g in np.tan(np.arctan(g0) + np.radians(np.arange(-20, 20.1, 1.0))):
            w = self.HALF * self.R * np.hypot(1, g)
            q = (c[ax] + g0 * (m - c[k])) + np.arange(-.03, .0301, .0015)[:, None] + g * (E[:, 0] - m)      # middle line: shifts x lines
            cost = 0
            for d, f in ((q - w - E[:, 1], E[:, 3]), (E[:, 2] - q - w, E[:, 4])):      # > 0: trail outside the band
                cost = cost + np.where(d > 0, np.minimum(d, .015), np.minimum(-d, .015) * (.05 + .75 * f))
            cost = cost.mean(1)
            j = int(cost.argmin())
            if best is None or cost[j] < best[0]:
                best = (cost[j], g, q[j, 0] - g * (E[0, 0] - m))
        _, g, at = best
        v = np.array([g, 1.0]) if ax == 0 else np.array([1.0, g])
        v = v / np.hypot(*v)
        return (np.array([at, m]) if ax == 0 else np.array([m, at])), (v if v @ u > 0 else -v)

    def touched(self, p, figs, rod):
        """What did the ball hit at this point? figs: per rod the figure positions at that moment"""
        x, y = p
        if abs(x) > self.xw - .014:
            return "wall", None
        if abs(abs(y) - self.yg) < .035 and abs(abs(x) - self.gx) < .035:
            return "post", None
        if abs(y) > self.yg - .03:
            return "end wall", None
        best = None
        for i in range(8):
            if i != rod and abs(y - self.ys[i]) < .115:
                q = float(np.abs(figs[i] - x).min())
                if q < .05 and (best is None or q + .3 * abs(y - self.ys[i]) < best[0]):
                    best = (q + .3 * abs(y - self.ys[i]), i)
        return ("figure", best[1]) if best else (None, None)

    def last_leg(self, ch, d):
        """For a goal: from the first time the ball is behind the goal line (or its nearest point) back to where
        that run towards the goal began. -> start index, chain up to there (a ball can bounce out again)"""
        y = np.array([b["c"][1] * d for b in ch])
        x = np.array([abs(b["c"][0]) for b in ch])
        into = np.where((y > self.yg + .012) & (x < self.gx + .02))[0]
        k = int(into[0]) if len(into) else int(np.argmax(y))
        if y[k] < .25 or k == 0:
            return None, ch
        j = k
        while j > 0 and y[j] - y[j - 1] > -.012 and ch[j]["t"] - ch[j - 1]["t"] < .3 and (
                np.hypot(*(ch[j]["c"] - ch[j - 1]["c"])) > .35 * (ch[j]["t"] - ch[j - 1]["t"])):
            j -= 1
        return (j if j < k else None), ch[:k + 1]

    def study(self, ch, h, rod, d, figs_at, slides=None, T=None, off=None, goal=False):
        """The path after the hit. ch, h: from chain() and hit(). figs_at(t): figure positions per rod.
        slides, T, off: movement of the rod and places of its feet, to know how far the ball was carried sideways."""
        P0, t0 = ch[h]["c"], ch[h]["t"]
        used, last, end = [], P0, None
        b = ch[h]
        away = (b["c"][1] - self.ys[rod]) * d > .082                       # no foot reaches that far
        if away or b["run"] > .045 and abs(b["b"][1] - b["a"][1]) > .6 * b["run"]:     # already on its way in this picture
            a, e = (b["a"], b["b"]) if (b["b"][1] - b["a"][1]) * d > 0 else (b["b"], b["a"])
            used, P0 = [dict(b, a=a, b=e)], a
            if h and abs(ch[h - 1]["c"][1] - self.ys[rod]) < .115 and t0 - ch[h - 1]["t"] < .15 and (a[1] - ch[h - 1]["c"][1]) * d > -.02:
                P0, t0 = ch[h - 1]["c"], ch[h - 1]["t"]                    # the place before the hit is known as well
        for b in ch[h + 1:]:
            D = b["c"] - last
            if not goal and b["t"] - (used[-1]["t"] if used else t0) > .15 and np.hypot(*D) > .15:
                end = "lost"                                               # too long out of sight to say how it was hit; for a goal the end counts
                break
            fwd = D[1] * d
            speed = np.hypot(*D) / (b["t"] - (used[-1]["t"] if used else t0))
            if used and fwd < -.012:
                end = "back"
                back = b
                break
            if used and speed < .3:
                end = "stopped"
                break
            a, e = (b["a"], b["b"]) if (b["b"] - b["a"]) @ D >= 0 else (b["b"], b["a"])
            if b["c"][1] * d > self.yg + .012:                             # lying or bouncing about in the goal box
                end = "in goal"
                inside = b
                break
            used.append(dict(b, a=a, b=e))
            last = b["c"]
        seen = used
        if end == "lost" and used and np.hypot(*(used[-1]["c"] - P0)) < .035:
            return None
        if not used:
            if end != "in goal":
                return None
            seen = [dict(inside, run=0.0)]
        # how far can the ball have been carried or have rolled sideways before the hit?
        t1 = seen[0]["t"]
        pre = [b for b in ch[:h + 1] if t0 - .13 < b["t"] <= t0]
        roll = (pre[-1]["c"][0] - pre[0]["c"][0]) / (pre[-1]["t"] - pre[0]["t"]) if len(pre) > 1 else 0.0
        moved = [0.0, roll * (t1 - t0)]
        if slides is not None:
            w = (T >= t0 - .001) & (T <= t1 + .001)
            k = int(np.argmin(np.abs(T - t0)))
            moved += [float(slides[w].min() - slides[k]), float(slides[w].max() - slides[k])] if w.any() else []
        reach = (max(P0[0] + min(moved) - .012, -self.xw), min(P0[0] + max(moved) + .012, self.xw))
        F = Flight(self, rod, d, figs_at)
        pieces, V, causes, price = F.solve(P0, t0, seen, reach)
        one = pieces[0]
        if one.u is not None and used:                                     # measure its direction again, from both edges of the trail
            free = [b for b, k in zip(one.bs, one.ok) if k]
            c, u = self._sharpen((one.c, one.u), free)
            if abs(np.degrees(np.arccos(np.clip(u @ one.u, -1, 1)))) < 12:
                s0, s1 = one.first, one.last
                one.first, one.last = s0 + (one.c - c) @ u, s1 + (one.c - c) @ u
                one.c, one.u = c, u
                V[0], price = F.start(one, P0, t0, reach)
                if len(pieces) > 1:
                    V[1], _, causes[0] = F.corner(one, pieces[1])
        start, unseen = np.array(V[0], float), price > 8
        spread = .012
        if one.u is not None and slides is not None and not unseen and one.u[1] * d > .35:
            start, spread = self._settle(one, start, seen, t0, t1, slides, T, off, d)
        if unseen and one.u is not None:                                   # something happened between the foot and the first place seen
            start = one.c + one.u * one.first
        free = one.u is not None
        dirs = []
        for i, q in enumerate(pieces):
            u = q.u
            if u is None:
                e = q.bs[-1]["c"] - V[i]
                u = e / np.hypot(*e) if np.hypot(*e) > .004 else np.array([0.0, d])
            dirs.append(u)
        tail = pieces[-1].c + pieces[-1].u * pieces[-1].last if pieces[-1].u is not None else np.array(seen[-1]["c"])
        V = [start] + [np.array(v, float) for v in V[1:]]
        for i in range(1, len(V)):
            V[i] = self._within(V[i - 1], V[i])
        at = pieces[-1].c if pieces[-1].u is not None else V[-1]
        if end == "back":                                                  # find the turning point as well
            c = None
            if back["run"] > .03:
                c = self._cross((at, dirs[-1]), self._line([(*back["a"], 1), (*back["b"], 1)]))
            if c is not None and (c - tail) @ dirs[-1] > -.01 and np.hypot(*(c - tail)) < .12:
                tail = c
        if end == "in goal" and not used:
            tail = np.array(inside["c"])
        V.append(self._within(V[-1], tail))
        # speed: from place to place between pictures on the first straight piece, and from the length of the streaks
        ex = []
        for a, b in zip(used, used[1:]):
            dist = float(np.hypot(*(b["c"] - a["c"])))
            v = dist / (b["t"] - a["t"])
            if min(a["run"], b["run"]) > .04 and v > 2:
                ex.append((a["run"] + b["run"]) / 2 / v)
        way = one.bs + ([inside] if end == "in goal" and used and len(pieces) == 1 else []) if used else []
        pace = float(np.hypot(*(way[-1]["c"] - way[0]["c"]))) / (way[-1]["t"] - way[0]["t"]) if len(way) > 1 else 0.0
        carried = [b["c"].tolist() for b in ch[:h + 1] if t0 - .45 < b["t"] <= t0 and abs(b["c"][1] - self.ys[rod]) < .115]
        out = dict(carried=carried, spread=float(spread), unseen=bool(unseen), points=[v.tolist() for v in V], dir=dirs[0], start=start, free=free, end=end, pace=pace, exposure=ex,
                   run=max([b["run"] for b in used[:2]] + [0.0]), t0=t0, t1=t1, before=np.array(P0), price=float(price),
                   c1=seen[0]["c"], last_dir=dirs[-1], last=(at, dirs[-1]), used=used, one=[b for b in one.bs if b["t"] < t1 + .1] if used else [], inside=inside if end == "in goal" else None)
        t_at = lambda p: min(seen, key=lambda b: np.hypot(*(b["c"] - p)))["t"]
        turns = []
        for i in range(1, len(V) - (end != "back")):
            ang, (what, who) = None, (None, None)
            if i < len(V) - 1:
                ang = float(np.degrees(np.arccos(np.clip(dirs[i - 1] @ dirs[i], -1, 1))))
                what, who = causes[i - 1]
                if ang < 7:
                    continue
            else:
                what, who = self.touched(V[i], figs_at(t_at(V[i])), rod)
            turns.append(dict(x=float(V[i][0]), y=float(V[i][1]), what=what, rod=who, angle=ang))
        out["turns"] = turns
        return out

    def _within(self, a, b):
        """The way from a to b, but not further than the walls and the back of the goal"""
        p = a + (b - a) * np.linspace(0, 1, 41)[:, None]
        x, y = np.abs(p[:, 0]), np.abs(p[:, 1])
        ok = (x < self.xw + .02) & ((y < self.yg + .01) | (x < self.gx + .01) & (y < self.yg + .14))
        return p[max(int(np.argmin(ok)) - 1, 0)] if not ok.all() else np.asarray(b, float)

    def _settle(self, one, start, seen, t0, t1, slides, T, off, d):
        """The place of the hit, from two sources that each know it only roughly: the line of the trail followed
        backwards (worse, the shorter the trail and the further away), and the foot, because the ball was in front
        of it at that moment. The line is then turned a little about the middle of the trail to fit.
        -> place, how exactly it is known across (metres)"""
        mid = one.c + one.u * (one.first + one.last) / 2
        long = max(one.last - one.first, .02)
        far = float(np.hypot(*(mid - start)))
        s1 = np.hypot(.003, .0045 * far / long / np.sqrt(max(len(one.bs) / 2, 1)))
        th = self.hit_time(one.bs, start, seen[0], t0, t1)
        feet = np.interp(th, T, slides) + off
        foot = float(feet[int(np.argmin(np.abs(feet - start[0])))])
        away = abs(start[0] - foot)
        if away > .05:
            return start, s1
        near = (T > th - .04) & (T < th + .04)
        rod_v = np.ptp(slides[near]) / max(np.ptp(T[near]), .02) if near.sum() > 1 else 0.0
        s2 = np.hypot(.012, .006 * rod_v)
        w = s2 ** 2 / (s1 ** 2 + s2 ** 2)
        new = np.array([w * start[0] + (1 - w) * foot, start[1]])
        u = mid - new
        one.c, one.u = mid, u / np.hypot(*u)
        one.first, one.last = -long / 2, long / 2
        return new, float(s1 * s2 / np.hypot(s1, s2))

    def hit_time(self, bs, start, first, t0, t1):
        """When did the ball leave the foot? The time of the first picture after the hit, less the time the ball
        needed from the foot to where it was then."""
        e = self.exposure()
        v = [b["run"] / e for b in bs[:3] if b["run"] > .05] + [
            np.hypot(*(b["c"] - a["c"])) / (b["t"] - a["t"]) for a, b in zip(bs[:3], bs[1:3]) if b["t"] > a["t"]]
        far = float(np.hypot(*(np.asarray(first["c"]) - start)))
        v = max(v + [(far - .01) / max(t1 - t0, .012), .5])
        return float(np.clip(t1 - far / v, t0, t1))

    # ------------------------------------------------------------ the rod and the hit
    def rod_motion(self, i, frames, T):
        """Sideways position of a rod in every picture, found as one continuous movement: blurred pictures
        are carried by the sharp ones next to them."""
        live, S = self.tr.rods[i], []
        r = type(live)()                                                   # a private copy: the live tracker keeps running
        r.__dict__.update(live.__dict__)
        r.line = live.line - np.float32(self.roi[:2])
        tracker = self.tr
        for f in frames:
            sig = tracker._axis_colour(f, r)[0 if r.colour == "red" else 1]
            q = tracker._slide(sig, r)
            S.append(np.minimum(q - q.max(), 0) / max(q.max() - np.median(q), 4.0) * 6)
        S = np.array(S)
        x = r.slides
        D = np.abs(x[:, None] - x[None])
        best, back = S[0].copy(), []
        for i in range(1, len(S)):
            v = D / max(T[i] - T[i - 1], 1e-3)                             # metres per second
            w = best[None] - .25 * v - .5 * np.maximum(v - 2.5, 0) ** 2
            k = w.argmax(1)
            back.append(k)
            best = w[np.arange(len(x)), k] + S[i]
        j = int(best.argmax())
        path = [j]
        for k in back[::-1]:
            j = int(k[j])
            path.append(j)
        out = []
        for i, j in enumerate(path[::-1]):
            e = 0.0
            if 0 < j < len(x) - 1:
                a, b, c = S[i][j - 1], S[i][j], S[i][j + 1]
                if b >= max(a, c):
                    e = float(np.clip(.5 * (a - c) / (a - 2 * b + c - 1e-9), -.5, .5))
            out.append(float(x[j] + e * (x[1] - x[0])))
        return np.array(out)

    def contact(self, q, T, slides, off, d, ch, h, exposure):
        """How was the ball hit? Angles and sideways numbers as the shooter sees them: + = to the right.
        exposure: seconds the camera collects light, learned from the streaks."""
        right = d                                                          # shooter looks along d: +x is right for d = +1
        u = q["dir"]
        phi = float(np.degrees(np.arctan2(u[0] * right, u[1] * d)))
        far = float(np.hypot(*(np.array(q["c1"]) - q["start"])))
        v = [b["run"] / exposure for b in q["one"][:3] if b["run"] > .05]
        # figures hide a part of the streak, and the ball may have left later than the first picture: every one of
        # these is a lower limit, so the highest is the best
        gap = q["t1"] - q["t0"]
        if gap > .012:                                                     # otherwise it is one and the same picture
            v.append((far - .01) / gap)
        v = max(v + [q["pace"], .1])
        t = float(np.clip(q["t1"] - far / max(v, .5), q["t0"], q["t1"]))
        w = (T > t - .075) & (T < t + .045)
        rod_v = float(np.polyfit(T[w] - t, slides[w], 1)[0]) if w.sum() > 1 else 0.0
        pre = [b for b in ch[:h + 1] if b["t"] > q["t0"] - .13]
        ball_v = float((pre[-1]["c"][0] - pre[0]["c"][0]) / (pre[-1]["t"] - pre[0]["t"])) if len(pre) > 1 else 0.0
        out = dict(angle=phi, speed=float(v), t=t, rod_speed=rod_v * right, ball_speed=ball_v * right, offset=None, spread=None, along=None)
        out.update(self.meeting(q, T, slides, off, t) or {})
        return out

    def meeting(self, q, T, slides, off, t):
        """Where on the foot did the ball sit at the moment t of the hit, and how fast did the foot slide?"""
        u, x = q["dir"], q["start"][0]
        if u[1] * q["d"] < .35 or q["unseen"]:
            return None
        feet = np.interp(t, T, slides) + off
        i = int(np.argmin(np.abs(feet - x)))
        if abs(x - feet[i]) > .036:
            return None                                                    # cannot be: something was not seen
        side = np.sign(u[0]) or 1.0                                        # the side the ball went to
        k = int(np.clip(np.searchsorted(T, t) - 1, 0, len(T) - 2))
        g, z = min(k + 2, len(T) - 1), max(k - 1, 0)
        vs = [side * (slides[b] - slides[a]) / (T[b] - T[a]) for a, b in ((k, k + 1), (k, g), (z, k + 1)) if T[b] - T[a] > .012]
        return dict(offset=float((x - feet[i]) * side), spread=float(np.hypot(max(q["spread"], .004), .2 * abs(slides[k + 1] - slides[k]))),
                    along=float(max(vs)) if vs else 0.0, figure=i)

    # ------------------------------------------------------------ all together
    def exposure(self):
        return float(np.clip(np.median(self.exposures), .003, .034))

    def look(self, clip, rod, t, d, goal=False, grip=None, past=None):
        """clip: list of dict(t, im = cut(), rods = [(slide, angle)] * 8, ball = tracker's ball).
        rod: the rod that played the ball at time t, d: direction along Y. goal: a goal at time t instead;
        then the last part of the way is followed. Returns None if the ball could not be followed."""
        if len(clip) < 5:
            return None
        T = even([c["t"] for c in clip])
        prof = self.p["rods"]
        mid = [(np.arange(q["figures"]) - (q["figures"] - 1) / 2) * q["pitch"] for q in prof]
        off = [m + r.foot for m, r in zip(mid, self.tr.rods)] if self.tr is not None else mid      # feet
        fw = [-1 if q["side"] == "L" else 1 for q in prof]
        Y, S, L = self.yellow([c["im"] for c in clip], d)
        rest = np.median(L, 0).astype(np.int16)
        m0 = self.ball_yellow(S, Y, [c["ball"] for c in clip])
        B = []
        for s, c, l in zip(S, clip, L):
            figs = [(self.ys[i], c["rods"][i][0] + mid[i], c["rods"][i][0] + off[i], c["rods"][i][1], fw[i]) for i in range(8)]
            B.append(self.blobs(self.hide_figures(s, Y, figs), Y, m0, self.covered(l, rest, Y, figs)))
        B, self.others = self.second_ball(T, B, [c["ball"] for c in clip])
        first = [c["ball"] for c in clip if c["ball"]["seen"] and c["t"] <= t + 1e-3 and (goal or abs(c["ball"]["y"] - self.ys[rod]) < .12)]
        near = np.array([first[0]["x"], first[0]["y"]]) if first else np.array([0.0, self.ys[rod]])
        ch = self.chain(T, B, near)
        if len(ch) < 2:
            return None
        bank = None
        if goal:
            h, ch = self.last_leg(ch, d)
        else:
            h = self.hit(ch, rod, d, t)
            bank = self.bank(ch, rod, d, t)
            if bank and bank[0] is not None:
                h = bank[0]
            ch = self.fill(ch, h, T, B)
        if h is None or h >= len(ch) - 1 and not ch[h]["run"] > .045:
            return None
        figs_at = lambda u: [clip[int(np.argmin(np.abs(T - u)))]["rods"][i][0] + off[i] for i in range(8)]
        slides = self.rod_motion(rod, [c["im"] for c in clip], T) if self.tr is not None else None
        q = self.study(ch, h, rod, d, figs_at, None if goal else slides, T, off[rod], goal)
        if q is None:
            return None
        self.exposures = (self.exposures + q["exposure"])[-120:]
        q["d"], q["rod"], q["chain"], q["h"] = d, rod, ch, h
        q["bank"] = bank and bank[1]
        if self.tr is not None:
            q["slides"] = slides
            q["angles"], q["T"] = np.array([c["rods"][rod][1] for c in clip]), T
            q["con"] = self.contact(q, T, q["slides"], off[rod], d, ch, h, self.exposure())
            if past:
                q["lead"] = lead_up(past[0], past[1], off[rod], self.ys[rod], d, q["con"]["t"], [(b["t"], *b["c"]) for b in ch[:h + 1]])
            q["kind"], q["sure"] = self.kind(q, grip)
            q["style"] = self.style(q)[0]
        q["entry"] = self.entry(q, d)
        return q

    # ------------------------------------------------------------ very hard shots
    def faint(self, clip, rod, t, d, grip=None, past=None):
        """A very hard shot leaves only a trace too weak to look like a ball. If the ball was a goal, it flew from its
        foot into the goal: try all those straight lines and take the one with the most yellow on it.
        Returns dict(x at the goal line, start, points) or None."""
        T = even([c["t"] for c in clip])
        y0, yg = self.ys[rod], self.yg * d
        last = [k for k, c in enumerate(clip) if c["ball"]["seen"] and abs(c["ball"]["y"] - y0) < .12 and T[k] <= t + .12]
        if not last or len(clip) < 8:
            return None
        k0 = last[-1]
        P = np.array([clip[k0]["ball"]["x"], clip[k0]["ball"]["y"]])
        Y, _, L = self.yellow([c["im"] for c in clip], d)
        green = np.median(L[0][60:-60, 40:-40, 2]) - 1
        rows = np.where(((Y - y0) * d > .03) & ((Y - yg) * d < 0))[0]
        use = rows[::3]
        part = (Y[use] - P[1]) / (yg - P[1])
        # the ball can have been carried sideways by the foot after it was seen last
        slides = self.rod_motion(rod, [c["im"] for c in clip], T) if self.tr is not None else np.zeros(len(T))
        near = (T >= T[k0]) & (T <= T[k0] + .13)
        lo, hi = float(min(slides[near].min() - slides[k0], 0)), float(max(slides[near].max() - slides[k0], 0))
        dx, xg = [v.ravel() for v in np.meshgrid(np.arange(max(lo, -.12) - .03, min(hi, .12) + .0301, .006), np.arange(-.088, .0881, .004), indexing="ij")]
        strange = np.maximum(np.maximum(lo - dx, dx - hi), 0)              # further than the foot went
        lines = (P[0] + dx)[:, None] + (xg - P[0] - dx)[:, None] * part
        cols = np.clip(np.round((lines - self.X[0]) / MM).astype(int), 0, len(self.X) - 1)
        prof = self.p["rods"]
        mid = [(np.arange(q["figures"]) - (q["figures"] - 1) / 2) * q["pitch"] for q in prof]
        best = None
        for k in range(k0 + 1, len(clip)):
            if T[k] - T[k0] > .12:
                break
            away = np.abs(T - T[k]) > .045
            if away.sum() < 5:
                continue
            D = np.clip(L[k][..., 2] - np.maximum(np.median(L[away][..., 2], 0), green), -12, 25).astype(np.float32)
            D *= np.clip((11 - (L[k][..., 1] - np.median(L[away][..., 1], 0))) / 5, 0, 1).astype(np.float32)       # not skin or shirts
            figs = [(self.ys[i], clip[k]["rods"][i][0] + mid[i], clip[k]["rods"][i][0] + mid[i], clip[k]["rods"][i][1],
                     -1 if prof[i]["side"] == "L" else 1) for i in range(8)]
            free = self.hide_figures(np.ones_like(D), Y, figs)
            D = cv2.blur(D * np.where(free > .8, 1, .25).astype(np.float32), (1, 5))
            m = cv2.blur(D, (13, 1))                                       # as wide as a ball, against both sides of it
            f = cv2.blur(D, (9, 1))
            a, b = np.roll(f, 16, 1), np.roll(f, -16, 1)
            z = m - .5 * np.maximum(a, b) - .5 * np.minimum(a, b)
            q = z[rows][:, np.abs(self.X) < .3]
            z = np.clip(z / max(1.4826 * np.median(np.abs(q - np.median(q))), .35), -3, 7)
            c = np.cumsum(z[use[None], cols] - .9, 1)
            c = np.concatenate([np.zeros((len(c), 1)), c], 1)
            gain = c - np.minimum.accumulate(c, 1)
            j = gain.argmax(1)
            score = gain[np.arange(len(j)), j] - .25 * strange / .006 - .08 * np.abs(dx) / .006
            i = int(score.argmax())
            if best is None or score[i] > best[0]:
                a = int(np.argmin(c[i][:j[i] + 1]))
                best = (float(score[i]), D, use[a:j[i]], lines[i][a:j[i]], float(xg[i]), float(T[k] - T[k0]), float(P[0] + dx[i]))
        if best is None or best[0] < 70 or len(best[2]) < 12:
            return None
        _, D, rw, line, x1, dt, x0 = best
        # middle of the trace and its direction, measured again along the line
        R = np.arange(min(rw[0], rw[-1]), max(rw[0], rw[-1]) + 1)
        y, x = Y[R], np.interp(R, rw, line) if rw[0] < rw[-1] else np.interp(R, rw[::-1], line[::-1])
        for _ in range(3):
            j = np.round((x - self.X[0]) / MM).astype(int)
            g = np.clip(j[:, None] + np.arange(-19, 20), 0, len(self.X) - 1)
            v = D[R[:, None], g]
            v = np.clip(v[:, 9:30] - .5 * (v[:, :7].mean(1) + v[:, -7:].mean(1))[:, None], 0, None)
            w = v.sum(1) + 1e-6
            xx = (v * self.X[g[:, 9:30]]).sum(1) / w
            my, mx = np.average(y, weights=w), np.average(xx, weights=w)
            slope = (w * (y - my) * (xx - mx)).sum() / ((w * (y - my) ** 2).sum() + 1e-9)
            x = mx + slope * (y - my)
        ends = [x1, mx + slope * (yg - my), mx + (mx - x0) / (my - P[1]) * (yg - my)]         # three ways to get to the goal line
        end = float(np.median(ends))
        if abs(end) > self.gx + .02 or sorted(np.abs(np.array(ends) - end))[1] > .035:
            return None
        start = np.array([np.median([x0, mx - slope * (my - P[1]), mx - (end - mx) / (yg - my + 1e-9) * (my - P[1])]), P[1]])
        mid = np.array([mx, my])
        u = mid - start
        out = dict(x=end, d=d, rod=rod, speed=float(np.hypot(*u) / dt), before=P, carried=[P.tolist()], start=start, unseen=False)      # at least: it may have left later
        if self.tr is not None:
            prof = self.p["rods"][rod]
            off = (np.arange(prof["figures"]) - (prof["figures"] - 1) / 2) * prof["pitch"] + self.tr.rods[rod].foot
            one = Piece([dict(c=mid, a=mid, b=mid, run=0.0, t=T[k0] + dt)], d)
            one.c, one.u, one.first, one.last = mid, u / np.hypot(*u), -abs(y[-1] - y[0]) / 2, abs(y[-1] - y[0]) / 2
            start, spread = self._settle(one, start, one.bs, T[k0], T[k0] + dt, slides, T, off, d)
            q = dict(out, start=start, dir=one.u, spread=spread, one=[], pace=out["speed"], c1=mid, t0=T[k0], t1=T[k0] + dt, free=False, turns=[])
            out["con"] = self.contact(q, T, slides, off, d, [], 0, self.exposure())
            q["con"] = out["con"]
            if past:
                q["lead"] = out["lead"] = lead_up(past[0], past[1], off, self.ys[rod], d, q["con"]["t"])
            out["kind"], out["sure"] = self.kind(q, grip)
            out["style"] = self.style(q)[0]
            out["start"] = start
        out["points"] = [start.tolist(), mid.tolist(), [end, float(yg)]]
        return out

    def kind(self, q, grip=None):
        """How did the figure touch the ball? -> name, how sure (0..1). The rules follow a player's answers to 73 clips.
        straight:  the ball lies still and is shot straight ahead. On the 5-rod every straight pass is called that
        squared:   the ball rolls, but the foot cuts back against it, so that it goes straight ahead after all
        spray:     the ball rolls and is not cut back: it keeps its sideways speed and leaves at a slight angle
        brush:     flat front, and the sliding rod gives the angle. For passes: 5-rod and 2-rod, not the 3-rod
        chip:      hit with a corner of the foot, at an angle: the ball sits beside the middle of the foot, or leaves against its own roll
        side:      hit with the side of the figure: nearly sideways, or into the wall and off it
        Only for hits towards the opponent's goal."""
        c, spec = q["con"], self.p["rods"][q["rod"]]
        a = abs(c["angle"])
        if c["speed"] < .7 or q["unseen"] or q["d"] != (-1 if spec["side"] == "L" else 1):
            return None, 0.0                                        # too slow, not seen, or just passed back
        ok = 1.0 if q["free"] else .6
        way = np.sign(c["angle"]) or 1.0                            # everything below: + = to the side the ball left to
        roll = way * c["ball_speed"]
        slide = c["along"] if c["along"] is not None else way * c["rod_speed"]
        lead = q.get("lead") or {}
        style = self.style(q)[0]
        first = q["turns"][0] if q["turns"] else None
        into_wall = a > 35 and first is not None and first["what"] == "wall" and abs(first["y"] - self.ys[q["rod"]]) < .16
        far = np.hypot(*(np.array(q["c1"]) - q["start"])) > .12
        # the corner of the foot is about 12 mm beside its middle; the place is less exact while the rod slides
        beside = lambda mm: .5 if c["offset"] is None else .5 * (1 + erf((c["offset"] - mm / 1000) / max(c["spread"], .004) / 1.414))
        if (style == "bank" or into_wall) and a > 35 and spec["name"] == "3-rod":
            return "side", ok * .8
        if style == "slingshot":                                    # it comes rolling from the wall
            corner = beside(12.5)
            return ("chip", ok * corner * .8) if corner > .7 else ("spray", ok * .6)
        if style == "stick wall":
            return "straight", ok * .9
        if spec["name"] == "5-rod":
            if a > 35:
                return ("chip", ok * .6) if into_wall or not far else (None, 0.0)
            if a < 6:                                               # a small angle is a brush if the rod was sliding along
                if a >= 3.5 and slide > .55:
                    return "brush", ok * min(.5 + (slide - .55) / 4, .65)
                return "straight", ok * min(.55 + (6 - a) / 10, .95)
            corner = beside(30 if slide > .3 else 14)
            if corner > .5 and a > 11:
                return "chip", ok * corner
            return "brush", ok * min(.55 + (a - 6) / 12, .95) * (1 - .5 * corner)
        if style == "jump over":                                    # the figure comes over: flat, or with its corner
            return ("straight" if a < 9 else "chip"), ok * min(.55 + abs(a - 9) / 12, .95)
        if a > 52 and far and not into_wall:
            return None, 0.0                                        # seen again too far away to know how it left the foot
        if a > 60:
            return "side", ok * .7
        # did it lie still? 2 cm is about as much as it moves when a figure stands on it
        still = .4 if lead.get("moved") is None else float(np.clip(.5 + (.022 - lead["moved"]) / .024, 0, 1))
        if a < 10 and abs(roll) > .3:
            still *= .5
        flat = ("straight", still) if still >= .5 else ("squared", 1 - still)
        rolling = float(np.clip((roll - .15) / .25, 0, 1)) * (still < .7)      # to the side that it left to
        caught = c["offset"] is not None and c["offset"] < -.016    # the foot went past the ball to stop it: that is a cut back
        corner = beside(12.5)
        brushed = spec["name"] == "2-rod" and slide > max(.4, roll + .15)      # the rod slides much faster than the ball rolls
        if brushed and 3.5 <= a < 9:
            return "brush", ok * (.5 + (a - 4) / 25)
        if a < 5:
            return flat[0], ok * (.5 + .5 * flat[1])
        if roll < -.35 and a >= 11:                                 # against its own roll: only a corner can do that
            return "chip", ok * min(.6 + (a - 11) / 20, .9)
        if a < 14 and (caught or rolling < .3 and corner < .5):
            return flat[0], ok * min(.5 + (14 - a) / 18, .95) * (.5 + .5 * flat[1])
        if brushed and 9 <= a <= 40:
            corner = beside(24)
            return ("chip", ok * corner) if corner > .5 else ("brush", ok * (1 - corner) * min(.6 + (a - 9) / 15, .95))
        if corner > .6 and a >= 11:
            return "chip", ok * corner
        if rolling > .3 and slide < roll + .7 and a <= 33:
            return "spray", ok * (.45 + .5 * rolling) * (1 - .5 * corner)
        if a < 9:
            return flat[0], ok * .5
        if caught and a < 33:
            return "squared", ok * .4
        return "chip", ok * min(.4 + (a - 9) / 40, .7)

    def style(self, q):
        """What the player did with the ball up to the hit -> name or None (shot from where it lay), how sure. See moves.py"""
        c, a, L = q["con"], abs(q["con"]["angle"]), q.get("lead") or {}
        spec = self.p["rods"][q["rod"]]
        five = spec["name"] == "5-rod"
        if q["unseen"] or c["speed"] < .7 or q["d"] != (-1 if spec["side"] == "L" else 1):
            return None, 0.0
        if q.get("bank"):
            return q["bank"]["what"], min(.5 + (q["bank"]["speed"] - .9) / 3, .95)
        if a < 7 and abs(q["start"][0]) > self.xw - .035 and spec["name"] in ("2-rod", "5-rod") and L.get("swaps", 0) and (L.get("moved") or 0) > .03:
            return "stick wall", .8                                 # played to the wall, waited for there, and straight along it
        still = 0.0 if L.get("moved") is None else float(np.clip(.5 + (.022 - L["moved"]) / .024, 0, 1))
        if not five and still > .5 and L.get("stood") is not None and c.get("figure") is not None and L["stood"] != c["figure"] and a <= 45:
            return "jump over", min(still, .9)
        first = q["turns"][0] if q["turns"] else None
        if first and (first["what"] == "wall" or abs(first["x"]) > self.xw - .03) and a > 10 and (first["angle"] or 0) > 12 and not five and spec["name"] != "goalkeeper":
            return "bank", .7
        n = L.get("swaps", 0)
        if n >= (1 if five else 2):
            return "tic-tac", .6 if n == 1 else .8
        if five:
            return None, .8
        mine = -1 if spec["side"] == "L" else 1                     # the player stands on that side of the table
        if n == 1 and L["went"] and spec["name"] == "3-rod":
            return ("pull" if L["went"] * mine > 0 else "push") + " kick", .7
        side = lambda v: "pull" if v * mine > 0 else "push"
        if n == 1 or L.get("moved") is not None and L["moved"] <= .022:       # the same limit as between straight and squared
            return None, max(still, .5)
        if L.get("fake"):
            return side(L["fake"]) + "-" + side(L["shift"]), float(np.clip(.5 + (min(abs(L["fake"]), abs(L["shift"])) - .022) / .05, .5, .9))
        if abs(L.get("shift", 0)) > .022:
            return side(L["shift"]), float(np.clip(.5 + (abs(L["shift"]) - .022) / .06, .5, .95))
        return None, float(np.clip(.95 - abs(L.get("shift", 0)) / .05, .5, .95))

    def second_ball(self, T, B, balls):
        """In practice there may be another ball on the table, or in somebody's hand. What moves along steadily
        somewhere else while our ball is in sight is not our ball, and is not when ours is out of sight either."""
        tracks = []                                                        # places so far, how often seen beside ours
        for i, (bs, m) in enumerate(zip(B, balls)):
            left = list(range(len(bs)))
            for k in tracks:
                p, j = k["p"][-1], k["i"][-1]
                dt = T[i] - T[j]
                if dt > .16:
                    continue
                v = np.zeros(2)
                if len(k["p"]) > 2:
                    v = (p - k["p"][-3]) / max(T[j] - T[k["i"][-3]], .02)
                near = [(float(np.hypot(*(bs[a]["c"] - p - v * dt))), a) for a in left if bs[a]["q"] > .12 and bs[a]["run"] < .045]
                if near and min(near)[0] < .012 + .8 * dt:
                    a = min(near)[1]
                    left.remove(a)
                    k["p"].append(bs[a]["c"]); k["i"].append(i); k["b"].append(a)
                    k["beside"] += bool(m["seen"]) and np.hypot(m["x"] - bs[a]["c"][0], m["y"] - bs[a]["c"][1]) > .07
                    k["ours"] += bool(m["seen"]) and np.hypot(m["x"] - bs[a]["c"][0], m["y"] - bs[a]["c"][1]) < .03
            for a in left:
                if m["seen"] and bs[a]["q"] > .25 and bs[a]["run"] < .045 and np.hypot(m["x"] - bs[a]["c"][0], m["y"] - bs[a]["c"][1]) > .07:
                    tracks.append(dict(p=[bs[a]["c"]], i=[i], b=[a], beside=1, ours=0))
        gone = {(i, a) for k in tracks if k["beside"] >= 4 and k["beside"] > 2 * k["ours"] for i, a in zip(k["i"], k["b"])}
        return [[b for a, b in enumerate(bs) if (i, a) not in gone] for i, bs in enumerate(B)], len(gone)

    def bank(self, ch, rod, d, t):
        """Did the ball go from the figure into the side wall next to the rod? Then it either just bounces off (bank: it goes forward
        no faster than before), or is hit again as it comes back (slingshot).
        -> index in the chain of the last place before that second hit (None for a bank), and what, which wall and how fast"""
        y = self.ys[rod]
        for j in range(1, len(ch)):
            q = ch[j]
            if abs(q["c"][1] - y) > .125 or (q["c"][1] - y) * d > .095 or abs(q["t"] - t) > .32:
                continue
            side = float(np.sign(q["c"][0]))
            edge = max(side * q["a"][0], side * q["b"][0], side * q["c"][0])
            if edge < self.xw - .05:
                continue
            before = [p for p in ch[:j] if q["t"] - p["t"] < .30]
            if any((p["c"][1] - y) * d > .115 for p in before):            # it came back from the front: a rebound, not a shot
                continue
            v = [(side * (q["c"][0] - p["c"][0]) / (q["t"] - p["t"]), (q["c"][1] - p["c"][1]) * d / (q["t"] - p["t"])) for p in before
                 if .012 < q["t"] - p["t"] < .25 and side * p["c"][0] < self.xw - .07 and (q["c"][1] - p["c"][1]) * d < .07]
            if not v or max(v)[0] < (.9 if edge > self.xw - .022 else 1.6):
                continue
            k = j                                                          # it may roll back a little before it is hit
            while k + 1 < len(ch) and (ch[k + 1]["c"][1] - q["c"][1]) * d < .035 and abs(ch[k + 1]["c"][1] - y) < .115 and \
                    ch[k + 1]["t"] - q["t"] < .22 and side * ch[k + 1]["c"][0] > .12:
                k += 1
            if k + 1 >= len(ch) or ch[k + 1]["t"] - ch[k]["t"] > .2:
                continue
            out, dt = ch[k + 1]["c"] - ch[k]["c"], ch[k + 1]["t"] - ch[k]["t"]
            forward = out[1] * d / dt
            if abs(ch[k + 1]["c"][1] - y) < .03 and ch[k + 1]["run"] < .03 or -side * out[0] < .2 * abs(out[1]) or forward < .7:
                continue                                                   # it just rolls back, or was hit without coming off the wall
            hit_again = forward > 2 * max(max(v)[1], .2) + .6
            return k if hit_again else None, dict(what="slingshot" if hit_again else "bank", side=side, speed=float(max(v)[0]), t=float(q["t"]), forward=float(forward))
        return None

    def entry(self, q, d):
        """Where does the ball cross the goal line? -> dict(x, how) or None"""
        p, u = q["last"]
        goal = d * self.yg
        room = self.gx - self.R
        P = np.array(q["points"][-1])
        x = how = None
        if q["end"] == "in goal" and len(q["used"]) and abs(u[1]) < .3:
            i = q["inside"]["c"]
            f = (goal - P[1]) / (i[1] - P[1] + 1e-9)
            x, how = P[0] + (i[0] - P[0]) * np.clip(f, 0, 1), "seen"
        elif abs(u[1]) > .2 and u[1] * d > 0 and (goal - P[1]) * d < .36:
            x = p[0] + u[0] * (goal - p[1]) / u[1]
            how = "seen" if q["end"] == "in goal" else "followed"
        if x is None:
            return None
        dist = max((goal - P[1]) * d, 0)
        return dict(x=float(x), on=bool(abs(x) < room + .015), post=bool(room + .015 <= abs(x) < self.gx + self.R + .006), how=how,
                    dist=float(dist))
