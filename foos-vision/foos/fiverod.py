"""Reading the 5-rods: which ways are open for a pass, and what do the defender and the passer do again and again?

No AI, the same method as in goalie.py. Everything is seen by the player with the ball, and always from the side wall that is
nearest to the ball: "to the wall" = towards that wall. The other 5-rod can close three ways:

  wall     a wall pass, the ball stays at the side wall
  lane     a lane pass, about 10 cm from the wall. Most shots at goal from the 5-rod go through here as well
  inside   a lane pass further in, between the outer man and the next one

  Holds      collects every time a 5-rod has the ball (a "hold"), live or from a video
  judge      one pass or shot: which way it took, what became of it, and why
  Blocker    the defence: what is known about one player who defends with his 5-rod
The offence is in passer.py.
"""
import os
from itertools import combinations
import numpy as np
from .goalie import ENOUGH, FOOT, HZ, RB, SEE, Goalie, Recorder, facing, points, run_up, speed
from .shooter import _range

WAYS = ("wall", "lane", "inside")
AT = np.array([-.306, -.234, -.160])                         # m from the middle of the table: where such a pass meets the other 5-rod
HIT = np.array([-.278, -.257, -.176])                        # and where the ball is when it is hit
EDGES = (-.275, -.195, -.120)                                # between wall and lane, lane and inside, inside and the middle of the table
SHARE = np.array([.42, .48, .10])                            # how often each way is taken: 624 passes in five videos
CLEAR = FOOT + RB                                            # a foot closer to the ball than this touches it
FIVE, OWN3, GOAL = .165, .330, .695                          # m in front of the 5-rod: the other 5-rod, the own 3-rod, the goal line
FIGS = (np.arange(5) - 2) * .1245                            # the five men on the rod
THREE = (np.arange(3) - 1) * .199                            # the three men of the own 3-rod
OUTER = FIGS[0]
FLY = .10                                                    # s from the hit to the other 5-rod
WHY = ("already closed", "closed before the hit", "the 5-rod got there", "looked open")
LATER = ("own 3-rod not there", "3-rod did not hold it", "cannot be told")
# where the outer man stands, by what he closes
ZONES = ("on the wall", "between", "on the lane", "far from the wall")
CUTS = AT[0] + CLEAR - OUTER, AT[1] - CLEAR - OUTER, AT[1] + CLEAR - OUTER
# the 21 defenders of five videos: average, and how far they really differ (see SCALE in goalie.py). How many passes they stopped is
# not a score: in 19 players it did not differ more than luck does
SCALE = dict(cover=(.373, .032), random=(.122, .043), total=(.743, .038))
WIDE = (.125, .27, .24)                                      # usual uncertainty of the three with one hold; it falls with the square root of their number
STOPPED = .37                                                # share of the passes that the other 5-rod stops
OWN = 40                                                     # holds after which this player counts as much as all others together, see outlook


def run_time(d):
    """s: how long the ball runs sideways before the hit, for d metres (measured on 624 passes)"""
    return np.minimum(.05 + 5 * d, .20 + 1.84 * d)


# ---------------------------------------------------------------------------------------------------- collecting
class Hold:
    """One time that a 5-rod had the ball. t: seconds since it got it. d: the other 5-rod, c: own 3-rod, o: own 5-rod, b: ball."""
    def __init__(self, rod, t0, t, d, c, o, b, end, hit, last, way=()):
        self.rod, self.t0, self.end, self.hit, self.last = rod, t0, end, hit, last
        self.t, self.d, self.c, self.o, self.b = (np.asarray(v, float) for v in (t, d, c, o, b))
        self.way = list(way)                                 # the ball around the hit where it was seen: (t, across, forward, other 5-rod, own 3-rod)
        self.log = None                                      # what the game saw: dict(kind, by, ...), see results
        self.goal, self.spot = False, None                   # spot: number of the way it took, see Blocker.adaption
        side, now = np.empty(len(self.b)), -1.0 if self.b[0] > .02 else 1.0
        for i, v in enumerate(self.b):                       # which wall is nearest? In the middle of the table it does not flicker
            now = 1.0 if v < -.02 else -1.0 if v > .02 else now
            side[i] = now
        self.side = side
        self._fly = -1, None

    @property
    def D(self):                                             # seen from the wall that is nearest to the ball
        return self.side * self.d

    @property
    def B(self):
        return self.side * self.b

    @property
    def shot(self):                                          # it was played forwards, and not only rolled away
        return self.flight() is not None

    def flight(self):
        if self._fly[0] != len(self.way):                    # live, the ball can still be on its way
            f = flight(self)
            self._fly = len(self.way), f
            if f:                                            # now it is known when it was hit, and so when the last run to it began
                self.end = run_up(self.t, self.b, f["hit"])
        return self._fly[1]


class Holds(Recorder):
    """Feed it every picture: step(s) with the result of Session.step. Finished holds are returned."""
    RODS = (3, 4)

    def row(self, s, rod):
        e, (five, three), b, q = facing(rod), ((4, 5) if rod == 3 else (3, 2)), s["ball"], s["rods"]
        mid = lambda i: e * float(np.mean(q[i]["feet"]))
        return (s["t"], mid(five), mid(three), mid(rod), e * b["x"] if b["seen"] else np.nan, bool(q[five].get("hand")), q[five].get("known", True), self.ahead(b, rod))

    def after(self, s, q):
        r = self.row(s, q.rod)
        return r[0] - q.t0, r[4], r[7], r[1], r[2]

    def finish(self):
        rod, q, first, last = self.now, np.array(self.rows, float), self.first - 1, self.last
        self.now = None
        seen, ok = np.isfinite(q[:, 4]), q[:, 6] > 0
        if len(q) < 8 or q[last - 1, 0] - q[first, 0] < .5 or ok.mean() < .7 or seen.sum() < 5:
            return None
        if q[:, 5].mean() < .5 and np.ptp(q[first:last, 1]) < .02 and q[last - 1, 0] - q[first, 0] > 1:
            return None                                      # nobody defends: no hand on the rod and it does not move
        t0 = q[first, 0]
        T = np.arange(q[0, 0], q[-1, 0], 1 / HZ)
        at = lambda k, ok=slice(None): np.interp(T, q[ok, 0], q[ok, k])
        hit = q[last - 1, 0] - t0
        out = seen & (q[:, 0] > q[last - 1, 0] - .4)
        return Hold(rod, t0, T - t0, at(1, ok), at(2), at(3), at(4, seen), run_up(q[seen, 0] - t0, q[seen, 4], hit), hit, hit, zip(q[out, 0] - t0, *(q[out, k] for k in (4, 7, 1, 2))))


def flight(p):
    """The ball after the hit -> dict(hit, t, x: when and where it met the other 5-rod, far, speed, met) or None if it only rolled away.
    Places are seen from the wall that was nearest at the hit; met = False: it did not get as far as the other 5-rod."""
    w = p.way
    pair = next(((i, j) for i in range(len(w) - 1) for j in range(i + 1, min(i + 4, len(w)))
                 if w[i][0] < p.last + .35 and w[j][0] - w[i][0] < .21 and w[i][2] < .10 and w[j][2] > .06 and w[j][2] - w[i][2] > max(.035, 1.1 * (w[j][0] - w[i][0]))), None)
    if pair is None:
        return None
    i, j = pair
    while i + 1 < j and w[i + 1][2] - w[i][2] < .6 * (w[i + 1][0] - w[i][0]):       # still rolled
        i += 1
    k = j
    while k + 1 < len(w) and w[k + 1][0] - w[k][0] < .21 and w[k + 1][2] > w[k][2] + .01:
        k += 1
    q, e = [w[i]] + w[j:k + 1], 1.0 if w[i][1] < 0 else -1.0

    def cross(f):
        for a, b in zip(q, q[1:]):
            if a[2] < f <= b[2]:
                r = (f - a[2]) / (b[2] - a[2])
                return tuple(a[n] + r * (b[n] - a[n]) for n in range(5))
    met, own = cross(FIVE), cross(OWN3 - .02)
    a, b = q[0], q[-1]
    if met is None:                                          # stopped at the 5-rod: where would it have gone?
        r = (FIVE - a[2]) / (b[2] - a[2])
        met = a[0] + r * (b[0] - a[0]), float(np.clip(a[1] + r * (b[1] - a[1]), -.331, .331)), FIVE
    gap3 = float(np.abs(e * own[4] + THREE - e * own[1]).min()) if own else None
    return dict(side=e, hit=q[0][0], at=e * a[1], t=met[0], x=e * met[1], far=q[-1][2], met=b[2] >= FIVE, speed=max((v[2] - u[2]) / (v[0] - u[0]) for u, v in zip(q, q[1:])), gap3=gap3)


def results(P, log):
    """Marks every hold of P with what the game saw: p.log and p.goal"""
    E = [e for e in log if e.get("rod") in Holds.RODS and e["kind"] in ("pass", "pass lost", "shot", "GOAL") and not e.get("own_goal")]
    for p in P:
        f = p.flight()
        t = p.t0 + (f["hit"] if f else p.last)
        near = [e for e in E if e["rod"] == p.rod and (-.45 < (e.get("hit_at") or e["t"]) - t < .5 or (e["kind"] == "GOAL" and -.2 < e["t"] - t < 1.5))]
        p.goal = any(e["kind"] == "GOAL" and e.get("counted") is not False for e in near)
        near = [e for e in near if e["kind"] != "GOAL"]
        e = min(near, key=lambda e: abs((e.get("hit_at") or e["t"]) - t)) if near else None
        p.log = None if e is None else {k: e.get(k) for k in ("kind", "by", "hit", "style")}


def gap(p, t, x, side):
    """m from the ball to the middle of the nearest foot of the other 5-rod at time t, for a ball at x"""
    return float(np.abs(side * np.interp(t, p.t, p.d) + FIGS - x).min())


def judge(p):
    """-> dict(kind, end, why, way, ...) or None if the ball was not played (it rolled away) or nobody can tell what became of it.
    kind: pass or shot. end: caught, 5-rod (stopped by it), lost later, goal, no goal. way: 0 wall, 1 lane, 2 inside, 3 middle."""
    f = p.flight()
    if f is None:
        return None
    k, by = (p.log or {}).get("kind"), (p.log or {}).get("by")
    side, x, five = f["side"], f["x"], 4 if p.rod == 3 else 3
    o = dict(kind="shot" if p.goal or k == "shot" else "pass", way=int(np.digitize(x, EDGES)), x=x, at=f["at"], start=side * float(np.interp(p.end, p.t, p.b)), time=f["hit"],
             run=max(0.0, f["hit"] - p.end), speed=f["speed"], side=side, why="", hit=(p.log or {}).get("hit"), gap3=f["gap3"])
    decide = max(p.end - SEE, .05)
    room = [gap(p, t, x, side) - CLEAR for t in (decide, p.end, f["hit"], f["t"])]
    o.update(room=room[3], was_open=[r > 0 for r in room])
    if p.goal:
        o["end"] = "goal"
    elif k == "shot":
        o["end"] = "no goal"
    elif k == "pass":
        o["end"] = "caught"
    elif by == five or f["far"] < .215:
        o["end"] = "5-rod"
        o["why"] = WHY[3] if room[3] > .006 else WHY[0] if room[0] <= .006 else WHY[1] if room[2] <= .006 else WHY[2]
    elif k == "pass lost":
        o["end"] = "lost later"
        o["why"] = LATER[2] if f["gap3"] is None else LATER[0] if f["gap3"] > CLEAR else LATER[1]
    else:
        return None
    return o


# ---------------------------------------------------------------------------------------------------- one moment
def open_ways(D):
    """Room (m) beside the nearest foot on each way, above 0 it is open. D: the 5-rod, seen from the wall at the ball"""
    return np.abs(np.asarray(D)[..., None, None] + FIGS - AT[:, None]).min(-1) - CLEAR


def zone(D):
    """0 on the wall, 1 between, 2 on the lane, 3 far from the wall"""
    return np.digitize(D, CUTS)


def still(d):
    """for how many seconds has the rod been standing?"""
    o = np.zeros(len(d))
    for i in range(1, len(d)):
        o[i] = o[i - 1] + 1 / HZ if abs(d[i] - d[i - 1]) < .003 else 0
    return o


def picture(p):
    """What the passer can see at every moment: the other 5-rod, how it moves, and where it was half a second ago. (The place of the
    ball, the time and the own 3-rod did not make the forecast better.)"""
    half = np.maximum(np.arange(len(p.t)) - HZ // 2, 0)
    return np.c_[p.D / .025, np.clip(p.side * speed(p.d), -1.2, 1.2) / .35, p.side * p.d[half] / .05]


def arrives_open(p, see=SEE):
    """If he decides now: is each way open when the ball gets there? 1, 0 or nan (hold already over)"""
    n = len(p.t)
    j = np.round(np.arange(n)[:, None] + (see + run_time(np.abs(HIT - p.B[:, None])) + FLY) * HZ).astype(int)
    d = p.side[:, None] * p.d[np.minimum(j, n - 1)]
    y = (np.abs(d[..., None] + FIGS - AT[:, None]).min(-1) > CLEAR).astype(float)
    y[j >= n] = np.nan
    return y


SIGNS = [("outer man", ZONES), ("5-rod moves", ("to the wall", "not", "away from the wall")), ("5-rod stands still", ("under 0.3 s", "0.3 to 1 s", "over 1 s")),
         ("time", ("0-2 s", "2-5 s", "over 5 s")), ("ball", ("at the wall", "in front of the lane", "further in"))]
GROUP = [i for i, (_, v) in enumerate(SIGNS) for _ in v]


RULES = [c for k in (1, 2, 3) for c in combinations(range(len(GROUP)), k) if len({GROUP[i] for i in c}) == k]


def signs(p):
    """The same moment in words: a yes/no table with one column for every sign"""
    z, v, s, t, b = zone(p.D), p.side * speed(p.d), still(p.d), p.t, p.B
    return np.stack([z == i for i in range(4)] + [v < -.12, np.abs(v) <= .12, v > .12] + [s < .3, (s >= .3) & (s < 1), s >= 1] + [t < 2, (t >= 2) & (t < 5), t >= 5]
                    + [b < -.25, (b >= -.25) & (b < -.17), b >= -.17], 1)


def in_words(rule):
    return ", ".join("%s: %s" % (SIGNS[GROUP[i]][0], SIGNS[GROUP[i]][1][i - GROUP.index(GROUP[i])]) for i in rule)


# ---------------------------------------------------------------------------------------------------- the defence
class Blocker(Goalie):
    """One player who defends with his 5-rod. The memory and the forecast are those of Goalie, with three ways instead of five spots."""
    picture, signs, words, rules = staticmethod(picture), staticmethod(signs), staticmethod(in_words), RULES

    @staticmethod
    def free(p):
        return open_ways(p.D)

    @staticmethod
    def _moved(p, j, d, n=10):
        k = np.minimum(j + np.arange(n), len(p.t) - 1)
        return np.repeat(((p.d[k] - p.d[j]) * d)[:, None], 2, 1)

    def answers(self, without=None):
        return None

    def _moments(self, p, ways=None):
        i = np.where((p.t > .3) & (p.t < p.end))[0]
        y = arrives_open(p)[i]
        ok = np.isfinite(y).all(1)
        return i[ok], y[ok]

    def cover(self, P=None):
        """Share of the ways that is closed; ways that are used more often count more"""
        a, n = [], []
        for p in P or self.p:
            i = (p.t > .3) & (p.t < p.end)
            if i.sum() >= 10:
                a.append(((self.free(p)[i] <= 0) * SHARE).sum(1).mean())
                n.append(i.sum())
        return float(np.average(a, weights=n)) if a else np.nan

    def played(self):
        """[(hold, what became of it)] for all balls that were played at him, after results() has been called"""
        out = []
        for p in self.p:
            j = judge(p)
            p.spot = j["way"] if j and j["kind"] == "pass" and j["way"] < 3 else None
            if j:
                out.append((p, j))
        return out

    def scores(self):
        """Points from 0 to 100, 50 = the average player, as in Goalie.scores"""
        P = [p for p in self.p if len(self._moments(p)[0]) >= 10]
        if len(P) < ENOUGH:
            return None

        def raw(P, reps=3):
            a, gain = self.known(P, reps=reps)
            return np.array([self.cover(P), gain, a + gain])
        x = raw(P)
        J = np.array([raw([p for k, p in enumerate(P) if k % 6 != j], 2) for j in range(6)])
        # six parts tell the spread badly, so it is steadied by what is usual for so many holds
        se = np.sqrt((5 * 5 / 6 * ((J - J.mean(0)) ** 2).sum(0) + 10 * np.square(WIDE) / len(P)) / 15)
        out = {k: points(x[i], se[i], *SCALE[k], better) for i, (k, better) in enumerate((("cover", 1), ("random", -1), ("total", -1)))}
        go, clear, usual, n = self.chase(P)
        out["race"] = dict(mm=None if np.isnan(go) else round(go, 1), passes=n)
        out["adaption"] = self.adaption()
        return out

    def changes(self, p):
        """When does the outer man go from the wall to the lane or back? -> [(picture, 1 = to the lane / -1 = to the wall)]"""
        z, out, was = zone(p.D), [], None
        for i, k in enumerate(z):
            k = 0 if k == 0 else 2 if k == 2 else None
            if k is None or (i and p.side[i] != p.side[i - 1]):
                was = was if k is None else None
                continue
            if was is not None and k != was:
                out.append((i, 1 if k == 2 else -1))
            was = k
        return out

    def habits(self, seed=0):
        """Everything that is worth telling about this player, as numbers"""
        rng = np.random.default_rng(seed)
        P = [p for p in self.p if len(self._moments(p)[0]) >= 10]
        out = dict(name=self.name, holds=len(P), seconds=round(sum(len(self._moments(p)[0]) for p in P) / HZ), enough=len(P) >= ENOUGH)
        if len(P) < 3:
            return out
        W = [np.where((p.t > .3) & (p.t < p.end))[0] for p in P]
        n = np.array([len(w) for w in W], float)
        F, T, Z = [self.free(p)[w] > 0 for p, w in zip(P, W)], [p.t[w] for p, w in zip(P, W)], [zone(p.D)[w] for p, w in zip(P, W)]
        q = rng.integers(0, len(P), (600, len(P)))

        def shares(M):
            m = np.array([v.mean(0) for v in M])
            boot = (m[q] * n[q][..., None]).sum(1) / n[q].sum(1)[:, None]
            return [dict(share=float((m[:, i] * n).sum() / n.sum()), low=float(np.percentile(boot[:, i], 2.5)), high=float(np.percentile(boot[:, i], 97.5))) for i in range(m.shape[1])]
        out["open"] = [dict(way=w, **s) for w, s in zip(WAYS, shares(F))]
        out["stands"] = [dict(zone=z, **s) for z, s in zip(ZONES, shares([v[:, None] == np.arange(4) for v in Z]))]
        edge = np.array([0, 1, 2, 4, 7, 11])
        t, f = np.concatenate(T), np.concatenate(F)
        grid = lambda t: np.array([[f[(t >= a) & (t < b), i].mean() if ((t >= a) & (t < b)).sum() > HZ else np.nan for i in range(3)] for a, b in zip(edge, edge[1:])])
        real, null = grid(t), np.array([grid(np.concatenate([np.roll(x, rng.integers(len(x))) for x in T])) for _ in range(200)])
        z = (np.nan_to_num(real) - np.nan_to_num(null).mean(0)) / np.maximum(np.nan_to_num(null).std(0), .02)
        times = [sum(bool(((x >= a) & (x < b)).any()) for x in T) for a, b in zip(edge, edge[1:])]
        out["when"] = [dict(start=int(a), end=int(b), holds=c, share=[None if np.isnan(v) else round(float(v), 3) for v in r], unusual=[bool(abs(u) > 2.8 and c >= 6) for u in s])
                       for a, b, c, r, s in zip(edge, edge[1:], times, real, z)]
        v = np.concatenate([np.abs(np.gradient(p.d))[w] * HZ for p, w in zip(P, W)])
        C = [(p, i, d) for p, w in zip(P, W) for i, d in self.changes(p) if w[0] <= i <= w[-1]]
        wait = [p.t[b] - p.t[a] for p in P for c in [self.changes(p)] for (a, _), (b, _) in zip(c, c[1:])]
        out["moves"] = dict(still=float((v < .1).mean()), fast=float((v > .4).mean()), changes_per_10s=float(10 * len(C) / (n.sum() / HZ)),
                            stays=[round(float(x), 1) for x in np.percentile(wait, [25, 50, 75])] if len(wait) >= 8 else None,
                            with_ball=float(np.corrcoef(np.concatenate([p.d[w] for p, w in zip(P, W)]), np.concatenate([p.b[w] for p, w in zip(P, W)]))[0, 1]))
        out["race"] = self.race(P, rng)
        S = [j for _, j in self.played()]
        k = [j["end"] == "5-rod" for j in S if j["kind"] == "pass"]
        out["stopped"] = dict(passes=len(k), stopped=int(np.sum(k)), usual=STOPPED, **dict(zip(("low", "high"), _range(int(np.sum(k)), len(k)))))
        out["ways"] = []
        for i, w in enumerate(WAYS + ("middle",)):
            k = [j for j in S if j["kind"] == "pass" and j["way"] == i]
            out["ways"].append(dict(way=w, passes=len(k), stopped=sum(j["end"] == "5-rod" for j in k), caught=sum(j["end"] == "caught" for j in k), lost_later=sum(j["end"] == "lost later" for j in k),
                                    why={r: sum(j["why"] == r for j in k) for r in WHY}))
        k = [j for j in S if j["kind"] == "shot"]
        out["shots"] = dict(shots=len(k), goals=sum(j["end"] == "goal" for j in k))
        out["reads"], out["reads_held"], out["average"] = self.reads()
        out["test"], out["scores"] = self.test(), self.scores()
        return out


# ---------------------------------------------------------------------------------------------------- how open is it now?
USUAL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "usual5.npz")
_usual = {}


def gather(P, path=USUAL, many=12000, seed=0):
    """Makes usual5.npz from holds of many players: what usually happened next"""
    X, Y = [], []
    for p in P:
        i, y = Blocker()._moments(p)
        X.append(picture(p)[i])
        Y.append(y > 0)
    X, Y = np.concatenate(X), np.concatenate(Y)
    j = np.random.default_rng(seed).permutation(len(X))[:many]
    np.savez_compressed(path, x=np.round(np.clip(X[j], -30, 30) * 1000).astype(np.int16), y=np.packbits(Y[j], axis=1))


def usual():
    if not _usual:
        z = np.load(USUAL)
        _usual["all"] = z["x"].astype(np.float32) / 1000, np.unpackbits(z["y"], axis=1)[:, :3].astype(np.float32)
    return _usual["all"]


def outlook(blocker, now):
    """How likely is each way open for a pass that is decided now? At first it is what players usually do, and with every hold this
    player himself counts more."""
    all_, own = blocker.forecast(now, usual(), 70), blocker.forecast(now)
    n = len(blocker.p) if own is not None else 0
    return all_ if own is None else (n * own + OWN * all_) / (n + OWN)


# ---------------------------------------------------------------------------------------------------- keeping them
def save(path, rows):
    """All holds in one small file, so that they can be looked at again without the video. rows: (hold, defender, passer)"""
    P = [r[0] for r in rows]
    small = lambda v: np.round(np.clip(np.nan_to_num(v), -3.2, 3.2) * 1e4).astype(np.int16)
    way = np.concatenate([np.zeros((0, 5))] + [np.array(p.way, float).reshape(-1, 5) for p in P])
    log = [p.log or {} for p in P]
    np.savez_compressed(path, names=np.array([[r[1] or "", r[2] or ""] for r in rows]).reshape(-1, 2), log=np.array([[str(q.get(k) or "") for k in ("kind", "hit", "style")] for q in log]).reshape(-1, 3),
                        head=np.array([(p.rod, p.t0, p.t[0], len(p.t), p.end, p.hit, p.last, p.goal, -1 if q.get("by") is None else q["by"], len(p.way)) for p, q in zip(P, log)], float).reshape(-1, 10),
                        track=small(np.concatenate([np.zeros((0, 4))] + [np.c_[p.d, p.c, p.o, p.b] for p in P])), way=small(way[:, 1:]), way_t=way[:, 0].astype(np.float32))


def load(path):
    """-> list of (hold, defender, passer)"""
    z, out, a, b = np.load(path), [], 0, 0
    track, way = z["track"] / 1e4, np.c_[z["way_t"].astype(float), z["way"] / 1e4]
    for (rod, t0, first, n, end, hit, last, goal, by, w), (d, s), (kind, how, style) in zip(z["head"], z["names"], z["log"]):
        q, a = track[a:a + int(n)], a + int(n)
        p = Hold(int(rod), t0, first + np.arange(int(n)) / HZ, *q.T, end, hit, last, [tuple(v) for v in way[b:b + int(w)]])
        b += int(w)
        p.goal, p.log = bool(goal), dict(kind=str(kind), by=None if by < 0 else int(by), hit=str(how) or None, style=str(style) or None) if kind else None
        out.append((p, str(d), str(s)))
    return out
