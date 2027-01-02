"""When was the ball really in play?

Between a goal and the next kick-off, while a ball is fetched from the floor or while everybody has let go of the rods, nothing is
played. The numbers of that time stay in a saved game, because it is good to know how long a break took, but they are marked, and
figures like "how often was the ball hidden" or "how long did a rod have the ball" leave them out.
"""
from array import array
import numpy as np

FREE = 3.0                       # seconds without any hand on a rod: a time-out
AWAY = 4.0                       # seconds without the ball, although no rod had it: it is somewhere else
WHY = ("goal", "break", "ball away", "no hands", "waiting")          # if several are true, the first one counts
ACTIVE = ("shot", "GOAL", "pass", "pass lost", "loose ball caught")


def _runs(on):
    """-> (first, last) of every piece where on is true"""
    on = np.r_[False, np.asarray(on, bool), False]
    d = np.flatnonzero(on[1:] != on[:-1])
    return list(zip(d[::2], d[1::2] - 1))


def pauses(events, line, t0, t1):
    """events: Session.log, or as saved. line: see Timeline.
    -> list of (from, to, why) between t0 and t1, in order and not overlapping. why: goal, waiting, break, no hands, ball away"""
    E = sorted((e for e in events if e.get("counted") is not False), key=lambda e: e["t"])
    t, seen, hands, rod, reach = line
    out, S = [], t[seen]
    starts = sorted(e["played"] for e in E if e["kind"] in ("kick-off", "ball waiting"))
    active = sorted(e["t"] for e in E if e["kind"] in ACTIVE)

    on = hands[(t >= t0) & (t <= t1) & (hands > 0)]
    enough = .45 * float(np.median(on)) if len(on) else 0    # alone at the table it is one or two hands

    def again(a, b):
        """From when is it played again after a? The ball is seen most of a second, no hand in the table, and about as many hands on the rods as usual"""
        i, j = np.searchsorted(t, [a, b])
        for k in range(i, j, 3):
            q = slice(k, np.searchsorted(t, t[k] + 1.0))
            if seen[k] and seen[q].mean() > .5 and hands[q].mean() >= enough and not reach[q].any():
                return float(t[k])
        return b
    for e in E:
        k, a = e["kind"], e["t"]
        if k == "GOAL":
            b, q = next((v for v in starts if v > a), None), next((v for v in active if v > a + 2), None)
            if b is None or q is not None and q < b - 8 and not any(p["kind"] in ("kick-off", "ball waiting") and p["put"] - 3 < q for p in E if p.get("played") == b):
                b = again(a + 1.5, min(b or t1, a + 60))     # this kick-off was not seen: from the moment the ball is there again
            out.append((a, b, "goal"))
        elif k == "break":
            end = a + e["seconds"] if e.get("seconds") else a + 20
            out.append((a, again(a + .8, end), "break"))
        elif k in ("kick-off", "ball waiting"):
            put, i = e["put"], np.searchsorted(S, e["put"] - .05)
            for j in range(i, 0, -1):                        # if the ball had been away just before it was put there, the pause began then
                if put - S[j - 1] > 40 or j < i and put - S[j] > 3:
                    break
                if (S[j] if j < len(S) else put) - S[j - 1] >= 1.0:
                    put = float(S[j - 1])
                    break
            out.append((put, e["played"], "waiting"))
    for i, j in _runs(hands == 0):
        if t[j] - t[i] > FREE:
            out.append((float(t[i]), float(t[j]), "no hands"))
    for i, j in _runs(~seen & (rod < 0)):
        if t[j] - t[i] > AWAY:
            out.append((float(t[max(i - 1, 0)]), float(t[min(j + 1, len(t) - 1)]), "ball away"))
    L = []
    for a, b, why in sorted((max(a, t0), min(b, t1), w) for a, b, w in out):
        if b - a < .2:
            continue
        if L and a <= L[-1][1] + .3:
            L[-1] = [L[-1][0], max(L[-1][1], b), min(L[-1][2], why, key=WHY.index)]
        else:
            L.append([a, b, why])
    return [(round(a, 2), round(b, 2), w) for a, b, w in L]


def playing(P, t0, t1):
    """The other way round: -> list of (from, to) in which the ball was in play"""
    out, a = [], t0
    for b, c, *_ in P:
        if b - a > .05:
            out.append((round(a, 2), round(b, 2)))
        a = max(a, c)
    if t1 - a > .05:
        out.append((round(a, 2), round(t1, 2)))
    return out


def within(t, spans):
    """For every time: is it inside one of these?"""
    t, o = np.asarray(t, float), np.zeros(len(t), bool)
    for a, b in spans:
        o |= (t >= a) & (t <= b)
    return o


def in_pause(e, P):
    """Did this happen while nothing was played? The goal itself, the shot that made it and the kick-off belong to the game"""
    return e["kind"] in ACTIVE + ("ball lost", "possession over 12 s") and e.get("result") != "goal" and e["kind"] != "GOAL" and any(a + .1 < e["t"] < b - .1 for a, b, *_ in P)


def without(events, holds, P):
    """Only what happened in play. -> events, holds"""
    E = [e for e in events if not in_pause(e, P)]
    H = []
    for h in holds:
        L = [(max(a, h["t0"]), min(b, h["t1"])) for a, b, *_ in P if a < h["t1"] and b > h["t0"]]
        away = sum(b - a for a, b in L)
        if not L:
            H.append(h)
        elif h["t1"] - h["t0"] - away > .1:                  # a time-out while this rod had the ball
            a = next((b for a, b in L if a <= h["t0"] + .05), h["t0"])
            H.append(dict(h, t0=round(a, 2), t1=round(a + h["t1"] - h["t0"] - away, 2)))
    return E, H


class Timeline:
    """A few numbers for every measured picture of a running recording: time, ball seen, hands on the rods, rod that has the ball, hand in the table"""
    def __init__(self):
        self.t, self.n, self.by = array("d"), array("b"), 0.0

    def add(self, s, pos):
        self.t.append(s["t"])
        self.n.extend((bool(s["ball"]["seen"]), sum(bool(r.get("hand")) for r in s["rods"]), pos["rod"] if pos else -1, bool(s["reach_in"])))

    def lines(self):
        k = len(self.t)
        n = np.array(self.n[:4 * k], np.int8).reshape(-1, 4)
        k = min(k, len(n))
        return np.array(self.t[:k]) - self.by, n[:k, 0] > 0, n[:k, 1], n[:k, 2], n[:k, 3] > 0

    def shifted(self, by):
        """The same with its times counted from "by" """
        o = Timeline()
        o.t, o.n, o.by = self.t, self.n, self.by + by
        return o


def of_track(T):
    """The same from the numbers of a saved game, also an old one"""
    return np.asarray(T["t"], float), T["seen"] > 0, (T["hand"] > 0).sum(1), np.nan_to_num(T["has"][:, 0], nan=-1).astype(int), T["reach"] > 0
