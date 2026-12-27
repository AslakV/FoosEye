"""The way of the ball after a hit, from the few places where it was seen.

One rule does most of the work: a rolling ball goes straight until something touches it. So the places are
joined by as few straight lines as possible, and a change of direction is only believed where a figure, a wall
or a post could have caused it. The hit itself is where the line after the hit, followed backwards, meets the
ball's way before the hit (it often still rolls sideways with the foot at that moment).
"""
import numpy as np

SIG = .0045                                  # how exactly a place is known, across the way (metres)
OUT = 5.0                                    # price of a place that does not fit: something else that is yellow
TURN, ODD = 3.0, 9.0                         # price of a change of direction, and of one without a cause
ONE = 3.0                                    # price of a piece that rests on a single place


class Piece:
    """One straight piece through some blobs: a point c, a direction u (None: only one round dot), a price."""
    def __init__(self, bs, d):
        self.bs = bs
        P, W, K, Z = [], [], [], []
        for i, b in enumerate(bs):
            gap = min([np.hypot(*(q["c"] - b["c"])) for q in bs[max(i - 1, 0):i + 2] if q is not b] + [9])
            if b["run"] > .035 and gap > 1.15 * b["run"]:      # ends of a streak: only where pictures are far apart
                P += [b["a"], b["b"]]
                W += [.5, .5]
                K += [i, i]
                Z += [1.5 * SIG] * 2                           # the ends of a trail are less sharp than its middle
            elif b["run"] > .07:                               # a long one tells the direction by itself
                P += [b["c"], b["a"], b["b"]]
                W += [.6, .2, .2]
                K += [i] * 3
                Z += [SIG, 2 * SIG, 2 * SIG]
            else:
                P.append(b["c"])
                W.append(1.0)
                K.append(i)
                Z.append(SIG)
        P, W, K, Z = np.array(P), np.array(W), np.array(K), np.array(Z)
        self.cost, self.u, self.c = 0.0, None, bs[0]["c"]
        self.first = self.last = 0.0
        if np.hypot(*np.ptp(P, 0)) < .035:
            self.cost = OUT * (len(bs) - 1) * .5
            return
        w = W.copy()
        for _ in range(4):                                     # straight line; places far off it lose their say
            q = w / w.sum()
            c = q @ P
            D = P - c
            u = np.linalg.eigh((D * q[:, None]).T @ D)[1][:, 1]
            r = np.abs(D @ np.array([-u[1], u[0]])) / Z
            w = W / (1 + (r / 2) ** 2)
        way = bs[-1]["c"] - bs[0]["c"] if len(bs) > 1 else np.array([0.0, d])
        if u @ way < 0:
            u = -u
        self.c, self.u = c, u
        s = D @ u
        ok = np.zeros(len(bs), bool)
        for i in range(len(bs)):
            e = float((r[K == i] ** 2).mean())
            ok[i] = e < OUT
            self.cost += min(e, OUT)
        if not ok.any():
            ok[:] = True
        self.first, self.last = float(s[ok[K]].min()), float(s[ok[K]].max())
        g = [b for b, k in zip(bs, ok) if k]
        v0 = None
        for a, b in zip(g, g[1:]):                             # always forward, and never faster by itself
            v = (b["c"] - a["c"]) @ u / max(b["t"] - a["t"], 1e-3)
            if v < -.2:
                self.cost += 6
            elif v0 is not None and v > 1.7 * max(v0, .3) + .3:
                self.cost += min(3.0 * (v / (1.7 * max(v0, .3) + .3) - 1), 4)
            v0 = v
        self.ok = ok

    def at_y(self, y):
        return self.c + self.u * ((y - self.c[1]) / self.u[1])


def meet(a, b):
    """Where do two straight pieces meet? -> point, price of not meeting between the places seen"""
    A = np.array([a.u, -b.u]).T
    if abs(np.linalg.det(A)) < .06:
        return None, 6.0
    s, t = np.linalg.solve(A, b.c - a.c)
    far = max(a.last - s, t - b.first, 0) - .008
    return a.c + a.u * s, min((max(far, 0) / .01) ** 2, 12.0)


class Flight:
    def __init__(self, sm, rod, d, figs_at):
        self.sm, self.rod, self.d, self.figs_at = sm, rod, d, figs_at

    def cause(self, p, t):
        return self.sm.touched(p, self.figs_at(t), self.rod)

    def corner(self, a, b):
        """The change of direction between two pieces -> point, price, what caused it"""
        t = b.bs[0]["t"]
        v = np.hypot(*(b.bs[0]["c"] - a.bs[-1]["c"])) / max(t - a.bs[-1]["t"], 1e-3)
        odd = ODD * float(np.clip((v - .6) / 2, .15, 1))       # a slow ball can roll a curve on an uneven table
        if a.u is not None and b.u is not None:
            p, cost = meet(a, b)
            if p is not None:
                what = self.cause(p, t)
                return p, cost + TURN + (0 if what[0] else odd), what
            p = (a.c + a.u * a.last + b.c + b.u * b.first) / 2
            what = self.cause(p, t)
            return p, cost + TURN + (0 if what[0] else odd), what
        if a.u is not None:                                    # then only one round dot: where on the first line was it touched?
            e, best = a.bs[-1]["c"], None
            q = b.bs[0]["c"]
            for s in np.arange(a.last, a.last + .24, .01):
                p = a.c + a.u * s
                what = self.cause(p, t)
                if what[0]:
                    way = np.hypot(*(p - e)) + np.hypot(*(q - p))
                    if best is None or way < best[0]:
                        best = (way, p, what)
            if best:
                return best[1], TURN + 1, best[2]
            return e, TURN + odd, (None, None)
        p = a.bs[-1]["c"]
        what = self.cause(p, t)
        return p, TURN + (0 if what[0] else odd), what

    def start(self, piece, P0, t0, reach):
        """Where was the ball hit? reach: (lowest, highest) x it can have had, carried along by the foot.
        -> point, price"""
        b = piece.bs[0]
        if piece.u is None:
            return np.array([np.clip(b["c"][0], *reach), P0[1]]), 1.0
        if abs(piece.u[1]) < .2:                               # leaves sideways: must come from the ball's place
            r = abs((np.array(P0) - piece.c) @ np.array([-piece.u[1], piece.u[0]]))
            return np.array(P0), min((max(r - .01, 0) / .008) ** 2, 12.0)
        # usually it leaves from where it was seen last, but a sliding foot can take it along to the front of its swing
        front = self.sm.ys[self.rod] + .08 * self.d
        room = max((front - P0[1]) * self.d, 0)
        best = None
        for f in np.arange(0, room + 1e-6, .01):
            p = piece.at_y(P0[1] + f * self.d)
            p[0] = np.clip(p[0], -self.sm.xw, self.sm.xw)
            s = (p - piece.c) @ piece.u
            away = max(reach[0] - p[0], p[0] - reach[1], 0)
            sig = np.hypot(.008, .05 * abs(s - piece.first))   # following it far back is less exact
            c = min((away / sig) ** 2, 12.0) + (4 if s > piece.first + .03 else 0) + 25 * f
            if best is None or c < best[1]:
                best = (p, c)
        return best

    def solve(self, P0, t0, used, reach):
        """Cheapest way from the hit through all places -> pieces, corner points, causes, hit point, price of the hit"""
        n = len(used)
        S = {(i, j): Piece(used[i:j + 1], self.d) for i in range(n) for j in range(i, n)}
        best = {}
        for j in range(n):
            p, c = self.start(S[0, j], P0, t0, reach)
            best[0, j] = (c + S[0, j].cost, None, p, None)
        for i in range(1, n):
            for j in range(i, n):
                for h in range(i):
                    p, c, what = self.corner(S[h, i - 1], S[i, j])
                    c += best[h, i - 1][0] + S[i, j].cost + (ONE if i == j else 0) + (ONE if h == i - 1 and h == 0 else 0)
                    if (i, j) not in best or c < best[i, j][0]:
                        best[i, j] = (c, (h, i - 1), p, what)
        k = min((q for q in best if q[1] == n - 1), key=lambda q: best[q][0])
        pieces, V, W = [], [], []
        while k:
            pieces.append(S[k])
            V.append(best[k][2])
            W.append(best[k][3])
            k = best[k][1]
        pieces, V, W = pieces[::-1], V[::-1], W[::-1]
        return pieces, V, W[1:], self.start(pieces[0], P0, t0, reach)[1]
