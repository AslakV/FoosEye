"""Reading a goalie: where is the goal open while a 3-rod has the ball, and what does this goalie do again and again?

No AI: it only remembers where the defenders stood in this goalie's earlier possessions, and counts what happened next.

Everything is seen from the shooter: 1 = post nearest to him ... 3 = centre ... 5 = far post, "near" = towards him.
"The man" is the figure of the 2-rod that stands in front of the goal at that moment.
A "possession" is one time the 3-rod holds the ball.

  Recorder   collects the possessions, picture by picture, live or from a video
  Goalie     what is known about one goalie: habits, best reads, scores, and the forecast for right now
"""
import os
from collections import deque
from itertools import combinations
import numpy as np

HZ = 30                                                      # possessions are kept with 30 places per second
SPOTS = np.array([-.076, -.040, 0.0, .040, .076])            # where the ball's middle passes the goal line, m from the centre
NAMES = ("1 near post", "2 near half", "3 centre", "4 far half", "5 far post")
FOOT = .0095                                                 # half the width of a foot
SEE = .30                                                    # s from seeing a hole until the ball starts to run (said by a player: the ball is often being rocked)
RUN = (.075, 1.05)                                           # s, s/m: how long the sideways run to the hit takes (measured on 201 shots)
FLY = (.02, .045)                                            # s from the hit to the 2-rod and to the goalkeeper
SIDE = .03                                                   # m from the centre: "near", "middle" or "far"
MOVES = .15                                                  # m/s: slower counts as standing still
STOP = .258                                                  # m from the goalkeeper to the rubber stop on his rod
ENOUGH = 12                                                  # possessions before habits are worth telling
SHOTS = np.array([.20, .19, .17, .17, .27])                  # where shots go: 635 shots of the 3-rods in five videos
# the 21 goalies of these videos: average, and how far goalies really differ. A score of 50 is average, 65 is one such step better
SCALE = dict(cover=(.477, .032), random=(.210, .084), race=(16.2, 15.1), total=(.683, .110))
RB = .01725                                                  # half a ball
FRONT, TWO, ONE, LINE = .050, .165, .330, .365               # m in front of the 3-rod: ball when it is hit, 2-rod, goalkeeper, goal line
OWN = 12                                                     # possessions after which this goalie counts as much as all others together, see outlook
DEFENDERS = {5: (6, 7), 2: (1, 0)}                           # 3-rod with the ball -> 2-rod and goalkeeper against it


def facing(rod):
    """1 for a rod of the left team, -1 for the right team: across the table as the player on this rod sees it, near = negative"""
    return 1 if rod in (0, 1, 3, 5) else -1


class Ways:
    """Shots to choose from: where the ball is hit, where it passes the 2-rod and the goalkeeper, and how far from the middle of a
    foot it must stay. goal: where it goes in (m from the centre). angle: degrees, + = towards the far side."""
    def __init__(self, goal, angle=0):
        self.goal, self.angle = np.asarray(goal, float), np.broadcast_to(np.asarray(angle, float), np.shape(goal))
        t = np.tan(np.radians(self.angle))
        self.hit, self.two, self.one = (self.goal - t * (LINE - y) for y in (FRONT, TWO, ONE))
        self.clear = FOOT + RB / np.cos(np.radians(self.angle))


STRAIGHT = Ways(SPOTS)
# The chip back into the centre: the ball is hit between spots 4 and 5 (from the far side), or between 1 and 2 (from the near side),
# goes past the man of the 2-rod at an angle and in at spot 3. See "Diagonal shots" in the README
DIAGONAL = Ways([0, 0], [-12, 12])


def hidden_keeper(bright, xs, travel=.076):
    """The goalkeeper next to the camera can be hidden behind the goal. The dark rubber stop on the same rod is not.
    bright: brightness along the rod at the places xs. Returns his place and how clear the stop was."""
    c = np.r_[0, np.cumsum(bright, dtype=float)]

    def mean(a, b):
        i, j = np.clip(np.searchsorted(xs, a), 0, len(xs)), np.clip(np.searchsorted(xs, b), 0, len(xs))
        return (c[j] - c[i]) / np.maximum(j - i, 1)
    s = np.arange(-travel - .004, travel + .0041, .0005)
    left, right = mean(s + STOP - .024, s + STOP - .012), mean(s + STOP + .012, s + STOP + .020)
    q = .5 * np.minimum(left, right) + .5 * left - mean(s + STOP - .006, s + STOP + .006)
    k = int(q.argmax())
    return float(s[k]), float(q[k])


# ---------------------------------------------------------------------------------------------------- collecting
class Possession:
    """One time that a 3-rod held the ball. t: seconds since it got it. g, m: goalkeeper and both men. b: ball."""
    def __init__(self, rod, t0, t, g, m, b, shot=False, end=None, hit=None, way=(), last=None):
        self.rod, self.t0, self.shot = rod, t0, shot
        self.way = list(way)                                 # the ball after the hit where it was seen: (t, across, forward from the 3-rod)
        self.spot = self.goal = self.entry = None            # where the shot went (0-4) and whether it was a goal: see shooter.judge
        self.t, self.g, self.m, self.b = (np.asarray(v, float) for v in (t, g, m, b))
        self.end = self.t[-1] if end is None else end        # when the run-up to the shot began, or the ball was lost
        self.hit = self.end + .13 if hit is None else hit    # when the ball left the 3-rod
        self.last = self.hit if last is None else last       # when it was last seen at the 3-rod

    @property
    def slide(self):
        return self.m.mean(1)

    @property
    def man(self):
        return self.m[np.arange(len(self.m)), np.abs(self.m).argmin(1)]


class Recorder:
    """Feed it every picture: step(s) with the result of Session.step. Finished possessions are returned."""
    RODS = (5, 2)                                            # whose possessions

    def __init__(self, prof, ys):
        self.ys, self.rb = ys, prof["ball_diameter"] / 2
        self.off = [(np.arange(r["figures"]) - (r["figures"] - 1) / 2) * r["pitch"] for r in prof["rods"]]
        self.reach = np.sqrt(prof["foot_length"] ** 2 - (prof["rod_height"] - self.rb) ** 2) + .012 + self.rb
        self.now, self.rows, self.before = None, [], deque(maxlen=60)
        self.away, self.tail = 0, None

    def row(self, s, rod):
        """goalkeeper, both men, ball: from the shooter's view"""
        e = facing(rod)
        two, one = DEFENDERS[rod]
        m = np.sort(e * np.array(s["rods"][two]["feet"][:2]))
        b, q = s["ball"], s["rods"]
        held = [bool(q[i].get("hand")) for i in (two, one)]
        known = all(q[i].get("known", True) for i in (two, one))
        return (s["t"], e * q[one]["feet"][0], m[0], m[1], e * b["x"] if b["seen"] else np.nan, *held, q[rod]["turn"], known, self.ahead(b, rod))

    def ahead(self, b, rod):
        """how far the ball is in front of the 3-rod"""
        return (self.ys[rod] - b["y"]) * facing(rod) if b["seen"] else np.nan

    def after(self, s, q):
        """one place of the ball on its way after the hit"""
        return s["t"] - q.t0, facing(q.rod) * s["ball"]["x"], self.ahead(s["ball"], q.rod)

    def step(self, s):
        if s.get("repeat"):
            return None
        b, t, done, q = s["ball"], s["t"], None, self.tail
        if q is not None:                                    # the ball is still on its way after the hit
            if t - q.t0 > q.last + .8:
                self.tail = None
            elif b["seen"]:
                q.way.append(self.after(s, q))
        at = next((k for k in self.RODS if b["seen"] and abs(b["y"] - self.ys[k]) <= self.reach), None)
        if self.now is not None:
            self.rows.append(self.row(s, self.now))
            if at == self.now:
                self.away, self.last = 0, len(self.rows)
            else:
                self.away += b["seen"]
                if self.away > 3 or t - self.rows[self.last - 1][0] > 1.0:
                    done = self.tail = self.finish()
        if self.now is None and at is not None:
            self.now, self.away = at, 0
            self.rows = [self.row(q, at) for q in self.before if t - q["t"] < .5] + [self.row(s, at)]
            self.first = self.last = len(self.rows)
        self.before.append({k: s[k] for k in ("t", "rods", "ball")})
        return done

    def finish(self):
        """-> Possession, or None if it was too short, the rods were not held or the ball was hardly seen"""
        rod, q, first, last = self.now, np.array(self.rows, float), self.first - 1, self.last
        self.now = None
        if len(q) < 8 or q[last - 1, 0] - q[first, 0] < 1.0 or q[:, 8].mean() < .7 or np.isfinite(q[:, 4]).sum() < 5:
            return None
        # somebody must defend: a hand is seen on each rod, or the rod moves (the hand may be outside the picture)
        if any(q[:, h].mean() < .5 and np.ptp(q[first:last, x]) < .02 for h, x in ((5, 2), (6, 1))):
            return None
        t0 = q[first, 0]
        T = np.arange(q[0, 0], q[-1, 0], 1 / HZ)
        seen = np.isfinite(q[:, 4])
        at = lambda v, ok=slice(None): np.interp(T, q[ok, 0], v[ok])
        b = at(q[:, 4], seen)
        hit = q[last - 1, 0] - t0
        late = np.abs(q[:, 0] - q[last - 1, 0]) < .28
        ok = q[:, 8] > 0
        out = seen & (q[:, 0] > q[last - 1, 0] - .06)
        return Possession(rod, t0, T - t0, at(q[:, 1], ok), np.c_[at(q[:, 2], ok), at(q[:, 3], ok)], b, shot=bool(np.ptp(q[late, 7]) > 45),
                          end=run_up(q[seen, 0] - t0, q[seen, 4], hit), hit=hit, way=zip(q[out, 0] - t0, q[out, 4], q[out, 9]))


def run_up(t, b, end):
    """When did the last sideways run of the ball begin? Before that the goalie could not know where the shot goes."""
    ok = (t <= end + .017) & (t > end - 1.2)
    t, b = t[ok], b[ok]
    if len(t) < 6:
        return end
    k = len(b) - 1
    d = np.sign(b[k] - b[max(0, k - 3)]) or 1
    best = i = k
    while i > 0:
        i -= 1
        if (best_gain := (b[best] - b[i]) * d) >= 0:
            best = i
        elif best_gain < -.004:
            break
    while best < k - 1 and abs(b[best + 1] - b[best]) < .004:
        best += 1
    return float(t[best])


# ---------------------------------------------------------------------------------------------------- one moment
def room(g, m, spot, rb=RB):
    """Free space (m) beside the nearest foot for a ball that goes in at each spot: straight, or on one of the Ways. Below 0: it is stopped."""
    g, m = np.asarray(g), np.asarray(m)
    w = spot if isinstance(spot, Ways) else None
    two, one, clear = (w.two, w.one, w.clear) if w else (np.asarray(spot), spot, FOOT + rb)
    return np.minimum(np.abs(g[..., None] - one), np.abs(m[..., None] - two).min(-2)) - clear


def changes(p):
    """Moments when the other man of the 2-rod takes over: list of (index, -1 rod slid to the near side / 1 to the far side)"""
    s = p.slide
    c = np.where(s < 0, -1, 1)
    out = []
    for j in np.where(np.diff(c) != 0)[0]:
        a, b = s[max(0, j - 15):j + 1], s[j + 1:j + 16]
        if len(a) < 3 or len(b) < 3 or np.abs(a).max() < .05 or np.abs(b).max() < .05:
            continue
        if out and j - out[-1][0] < 4:                       # there and straight back
            out.pop()
            continue
        out.append((int(j), 1 if s[j + 1] > s[j] else -1))
    return out


def speed(x, w=3):
    """m/s over the last 0.1 s: only what could be seen at that moment"""
    return (x - np.r_[np.full(w, x[0]), x][:-w]) * HZ / w


def picture(p):
    """What the shooter could see at every moment: places and speeds of the defenders, place of the ball"""
    s = p.slide
    return np.c_[p.g / .03, s / .05, np.clip(speed(p.g), -1.2, 1.2) / .35, np.clip(speed(s), -1.5, 1.5) / .5, p.b / .05]


def arrives_open(p, answers=None, see=SEE, ways=STRAIGHT):
    """If the shooter decides now: is each spot open when the ball gets there? 1, 0 or nan (possession already over).
    A far spot takes longer than a near one, because the ball must first be moved there. In this time a goalie who races
    moves with the ball: with answers (see Goalie.answers) it is the share of his earlier answers that leave the spot open."""
    n = len(p.t)
    way = ways.hit - p.b[:, None]
    run = RUN[0] + RUN[1] * np.abs(way)
    hit = np.arange(n)[:, None] + (see + run) * HZ
    j2, j1 = (np.round(hit + f * HZ).astype(int) for f in FLY)
    over = j1 >= n
    j1, j2 = np.minimum(j1, n - 1), np.minimum(j2, n - 1)
    g, m = p.g[j1], p.m[j2]
    free = lambda g, m: np.minimum(np.abs(g - ways.one), np.abs(m - ways.two[None, :, None]).min(-1)) > ways.clear
    y = free(g, m).astype(float)
    if answers is not None:
        d, s, tau = np.sign(way), m.mean(-1), np.arange(10) / HZ
        y = np.mean([free(np.clip(g + d * np.interp(run + FLY[1], tau, a[:, 0]), -.078, .078),       # the rod has an end stop
                          m + (np.clip(s + d * np.interp(run + FLY[0], tau, a[:, 1]), -.172, .172) - s)[..., None]) for a in answers], 0)
    y[over] = np.nan
    return y


SIGNS = [("goalkeeper", ("near", "middle", "far")), ("man of the 2-rod", ("near", "middle", "far")),
         ("goalkeeper moves", ("near", "not", "far")), ("2-rod moves", ("near", "not", "far")),
         ("change of man", ("just now, rod slid near", "just now, rod slid far", "none for 2 s")),
         ("time", ("0-3 s", "3-6 s", "6-10 s", "over 10 s")), ("ball", ("near", "middle", "far"))]
GROUP = [i for i, (_, v) in enumerate(SIGNS) for _ in v]
RULES = [c for k in (1, 2, 3) for c in combinations(range(len(GROUP)), k) if len({GROUP[i] for i in c}) == k]


def signs(p):
    """The same moment in words: a yes/no table with one column for every sign a person can look for"""
    part = lambda x, w: [x < -w, np.abs(x) <= w, x > w]
    n, since, way = len(p.t), np.full(len(p.t), 99.0), np.zeros(len(p.t))
    for j, d in changes(p):
        since[j + 1:], way[j + 1:] = np.arange(n - j - 1) / HZ, d
    t = p.t
    return np.stack(part(p.g, SIDE) + part(p.man, SIDE) + part(speed(p.g), MOVES) + part(speed(p.slide), MOVES)
                    + [(since < .4) & (way < 0), (since < .4) & (way > 0), since > 2]
                    + [t < 3, (t >= 3) & (t < 6), (t >= 6) & (t < 10), t >= 10] + part(p.b, SIDE), 1)


def in_words(rule):
    return ", ".join("%s: %s" % (SIGNS[GROUP[i]][0], SIGNS[GROUP[i]][1][i - GROUP.index(GROUP[i])]) for i in rule)


# ---------------------------------------------------------------------------------------------------- one goalie
def points(x, se, mu, sd, better=1):
    """A score: 50 = average, 15 points for every step sd that people really differ. The less sure (se), the closer to 50."""
    if not np.isfinite(x + se):
        return dict(score=None, raw=None)
    trust = sd ** 2 / (sd ** 2 + se ** 2)
    v, r = 50 + 15 * better * trust * (x - mu) / sd, 1.645 * 15 * np.sqrt(1 - trust)
    v, lo, hi = (round(float(np.clip(q, 0, 100))) for q in (v, v - r, v + r))
    return dict(score=v, low=lo, high=hi, raw=round(float(x), 4))


def in_points(q):
    return "%3d  (%d to %d)" % (q["score"], q["low"], q["high"]) if q and q.get("score") is not None else "  -  too little to say"


class Goalie:
    picture, signs, words, rules = staticmethod(picture), staticmethod(signs), staticmethod(in_words), RULES

    @staticmethod
    def free(p):
        """at every moment: room at each spot, above 0 it is open"""
        return room(p.g, p.m, SPOTS)

    def __init__(self, name=""):
        self.name, self.p, self._books, self._ans = name, [], {}, (-1, None)

    def add(self, p):
        self.p.append(p)

    def __getstate__(self):                                  # for another process: without what can be worked out again
        return dict(name=self.name, p=list(self.p), _books={}, _ans=(-1, None))

    # ------------------------------------------------------------ the race
    def runs(self, P=None):
        """Real shots with a run-up: (possession, picture where the run began, direction)"""
        out = []
        for p in P or self.p:
            j, k = int(np.searchsorted(p.t, p.end)), min(int(np.searchsorted(p.t, p.hit)), len(p.b) - 1)
            if p.shot and abs(p.b[k] - p.b[j]) >= .025 and 12 <= j < len(p.t) - 9:
                out.append((p, j, float(np.sign(p.b[k] - p.b[j]))))
        return out

    @staticmethod
    def _moved(p, j, d, n=10):
        """How far goalkeeper and man have moved the way of the ball 0, 1, 2 ... pictures after picture j"""
        k = np.minimum(j + np.arange(n), len(p.t) - 1)
        c = np.abs(p.m[j]).argmin()
        return np.c_[p.g[k] - p.g[j], p.m[k, c] - p.m[j, c]] * d

    def answers(self, without=None):
        """What this goalie did each time the ball began to run, on top of the usual movement (m, for every 1/30 s).
        None for a goalie who does not clearly race. Each shot is kept by itself: many jump all the way or not at all,
        and an average of the two would be something that never happens."""
        if without is None and self._ans[0] == len(self.p):
            return self._ans[1]
        P = [p for p in self.p if p is not without]
        R, rng, out = self.runs(P), np.random.default_rng(0), None
        z = self.race(P).get("z")
        if z and max(z) > 3:
            R = [r for r in R if abs(np.interp(r[0].hit, r[0].t, r[0].b) - r[0].b[r[1]]) > .05] or R      # short ones give no time
            N = np.mean([self._moved(p, int(a), d) for p, j, d in R for a in rng.integers(6, max(7, j - 8), 12)], 0)
            # nobody answers within 0.1 s. What happened before that is the shooter's choice of the moment, not an answer
            out = np.array([(lambda q: (q - q[3]) * (np.arange(10) > 3)[:, None])(self._moved(*r) - N) for r in R[-40:]])
        if without is None:
            self._ans = len(self.p), out
        return out

    # ------------------------------------------------------------ memory
    def _moments(self, p, ways=STRAIGHT):
        i = np.where((p.t > .3) & (p.t < p.end))[0]
        y = arrives_open(p, self.answers(), ways=ways)[i]
        ok = np.isfinite(y).all(1)
        return i[ok], y[ok]

    def _learn(self, P, ways=STRAIGHT):
        X, Y = [], []
        for p in P:
            i, y = self._moments(p, ways)
            if len(i) >= 10:
                X.append(self.picture(p)[i])
                Y.append(y)
        return (np.concatenate(X), np.concatenate(Y)) if X else None

    def forecast(self, now, book=None, k=40, ways=STRAIGHT):
        """How often was each spot open, the last times it looked like this? now: one line of picture()"""
        if book is None:
            n, book = self._books.get(id(ways), (0, None))
            if n != len(self.p):
                book = self._learn(self.p, ways)
                self._books[id(ways)] = len(self.p), book
        if book is None or len(book[0]) < 3 * k:
            return None
        X, Y = book
        now = np.atleast_2d(now)
        out = np.empty((len(now), Y.shape[1]))
        base = Y.mean(0)
        for a in range(0, len(now), 64):
            d = ((now[a:a + 64, None] - X[None]) ** 2).sum(-1)
            j = np.argpartition(d, k, 1)[:, :k]
            out[a:a + 64] = (Y[j].sum(1) + 5 * base) / (k + 5)
        return out

    # ------------------------------------------------------------ habits
    def table(self):
        """All moments of all possessions: signs, open or not, number of the possession"""
        S, Y, I = [], [], []
        for n, p in enumerate(self.p):
            i, y = self._moments(p)
            if len(i) >= 10:
                S.append(self.signs(p)[i])
                Y.append(y)
                I.append(np.full(len(i), n))
        return (np.concatenate(S), np.concatenate(Y), np.concatenate(I)) if S else None

    @classmethod
    def best_rules(cls, S, Y, I, least, seconds=6):
        """Every combination of up to three signs, best first: (careful value, share open, possessions, seconds, rule, spot).
        The share is an average over possessions, so that a single long one cannot decide."""
        ids, lab = np.unique(I, return_inverse=True)
        n, out = len(ids), []
        for c in cls.rules:
            m = S[:, c[0]].copy()
            for q in c[1:]:
                m &= S[:, q]
            if m.sum() < seconds * HZ:
                continue
            l = lab[m]
            cnt = np.bincount(l, minlength=n)
            ok = cnt >= 3
            if ok.sum() < least:
                continue
            w = np.minimum(cnt[ok], 45)
            for spot in range(Y.shape[1]):
                q = np.bincount(l, Y[m, spot], n)[ok] / cnt[ok]
                mu = (q * w).sum() / w.sum()
                se = np.sqrt((w ** 2 * (q - mu) ** 2).sum()) / w.sum()
                out.append((mu - se - .125 / np.sqrt(ok.sum()), mu, int(ok.sum()), m.sum() / HZ, c, spot))
        return sorted(out, key=lambda r: -r[0])

    def habits(self, seed=0):
        """Everything that is worth telling about this goalie, as numbers"""
        rng = np.random.default_rng(seed)
        P = [p for p in self.p if len(self._moments(p)[0]) >= 10]
        out = dict(name=self.name, possessions=len(P), seconds=round(sum(len(self._moments(p)[0]) for p in P) / HZ), enough=len(P) >= ENOUGH)
        if len(P) < 3:
            return out
        W = [np.where((p.t > .3) & (p.t < p.end))[0] for p in P]
        free = [room(p.g, p.m, SPOTS)[w] > 0 for p, w in zip(P, W)]
        T = [p.t[w] for p, w in zip(P, W)]
        n = np.array([len(w) for w in W], float)

        # --- where the goal is open, and when
        share = np.array([f.mean(0) for f in free])
        q = rng.integers(0, len(P), (600, len(P)))
        boot = (share[q] * n[q][..., None]).sum(1) / n[q].sum(1)[:, None]
        out["open"] = [dict(spot=i + 1, share=float((share[:, i] * n).sum() / n.sum()), low=float(np.percentile(boot[:, i], 2.5)), high=float(np.percentile(boot[:, i], 97.5))) for i in range(5)]
        edge = np.array([0, 3, 6, 9, 12, 16])
        t, f = np.concatenate(T), np.concatenate(free)
        grid = lambda t: np.array([[f[(t >= a) & (t < b), i].mean() if ((t >= a) & (t < b)).sum() > 2 * HZ else np.nan for i in range(5)] for a, b in zip(edge, edge[1:])])
        real = grid(t)
        # chance: the same possessions, but every one started at another moment
        null = np.array([grid(np.concatenate([np.roll(x, rng.integers(len(x))) for x in T])) for _ in range(200)])
        z = (np.nan_to_num(real) - np.nan_to_num(null).mean(0)) / np.maximum(np.nan_to_num(null).std(0), .02)      # too short = nan in both
        cover = [sum(bool(((x >= a) & (x < b)).any()) for x in T) for a, b in zip(edge, edge[1:])]
        out["when"] = [dict(start=int(a), end=int(b), possessions=c, share=[None if np.isnan(v) else round(float(v), 3) for v in r], unusual=[bool(abs(u) > 2.8 and c >= 6) for u in s])
                       for a, b, c, r, s in zip(edge, edge[1:], cover, real, z)]

        # --- how he moves
        vg, vs = (np.concatenate([np.gradient(x(p))[w] * HZ for p, w in zip(P, W)]) for x in (lambda p: p.g, lambda p: p.slide))
        C = []
        for p, w in zip(P, W):
            last = p.t[w[0]]
            for j, d in changes(p):
                if w[0] <= j <= w[-1] and j >= 9 and j + 18 < len(p.t):
                    C.append(dict(d=d, wait=p.t[j] - last, before=p.g[j - 8], after=p.g[j + 8], free=(room(p.g, p.m, SPOTS)[j + 3:j + 16] > 0).mean(0),
                                  signs=signs(p)[max(0, j - 9):j - 4].any(0), t=p.t[j]))
                    last = p.t[j]
        gap = np.concatenate([np.abs(p.g - p.man)[w] for p, w in zip(P, W)])
        out["moves"] = dict(goalie_still=float((np.abs(vg) < .1).mean()), man_still=float((np.abs(vs) < .1).mean()), together=float(np.corrcoef(vg, vs)[0, 1]),
                            changes_per_10s=float(10 * len(C) / (n.sum() / HZ)), side_by_side=float(((gap >= .025) & (gap <= .08)).mean()), apart=float((gap > .08).mean()),
                            behind=float((gap < .025).mean()))
        out["change"] = []
        for d in (-1, 1):
            c = [x for x in C if x["d"] == d]
            if len(c) < 6:
                continue
            to, was = (np.array([x[k] for x in c]) for k in ("after", "before"))
            place = lambda v: [int((v < -SIDE).sum()), int((np.abs(v) <= SIDE).sum()), int((v > SIDE).sum())]
            fr = np.array([x["free"] for x in c])
            out["change"].append(dict(slides="near" if d < 0 else "far", times=len(c), goalie_before=place(was), goalie_after=place(to),
                                      open_after=[round(float(v), 3) for v in fr.mean(0)], wait=[round(float(v), 1) for v in np.percentile([x["wait"] for x in c], [25, 50, 75])]))
        # what is seen right before a change more often than usual?
        S = np.concatenate([signs(p)[w] for p, w in zip(P, W)])
        tell = []
        if len(C) >= 15:
            usual, seen = S.mean(0), np.array([c["signs"] for c in C])
            five = np.concatenate([np.array([signs(p)[max(0, j - 2):j + 3].any(0) for j in w[::6]]) for p, w in zip(P, W)]).mean(0)    # chance for the same 5 pictures
            for i in range(len(GROUP)):
                if SIGNS[GROUP[i]][0] in ("goalkeeper", "man of the 2-rod", "goalkeeper moves", "2-rod moves", "ball"):
                    a, b = seen[:, i].mean(), five[i]
                    if a > .5 and a > 1.35 * b and (a - b) / np.sqrt(b * (1 - b) / len(C) + 1e-9) > 3.5:
                        tell.append(dict(sign=in_words((i,)), before_change=float(a), usually=float(b), n=len(C)))
        out["before_change"] = sorted(tell, key=lambda x: x["usually"] - x["before_change"])[:3]
        out["race"] = self.race(P, rng)
        # a trap: a spot that stands open, but is closed by the time a ball gets there, because the goalie races
        y = np.concatenate([self._moments(p)[1] for p in P]).mean(0)
        races = "z" in out["race"] and max(out["race"]["z"]) > 3
        out["trap"] = [dict(spot=i + 1, stands_open=out["open"][i]["share"], open_on_arrival=float(y[i])) for i in range(5) if races and out["open"][i]["share"] - y[i] > .15]
        out["reads"], out["reads_held"], out["average"] = self.reads()
        out["test"] = self.test()
        out["scores"] = self.scores()
        return out

    def race(self, P=None, rng=None):
        """Does the goalie run after the ball? How far goalkeeper and man moved the way of the shot, compared with what they do anyway."""
        rng = rng or np.random.default_rng(0)
        go = lambda p, j, d: (lambda q: np.r_[q[4], q[8] - q[4]])(self._moved(p, j, d))
        R = self.runs(P)
        if len(R) < 6:
            return dict(shots=len(R))
        A = [go(*r) for r in R]
        N = [go(p, int(a), d) for p, j, d in R for a in rng.integers(6, max(7, j - 8), 20)]
        A, N = np.array(A) * 1000, np.array(N) * 1000
        both = lambda M: np.c_[M[:, :2].mean(1), M[:, 2:].mean(1)]
        A, N = both(A), both(N)
        z = (A.mean(0) - N.mean(0)) / (N.std(0) / np.sqrt(len(A)))
        start = self._start(R, rng) if z.max() > 3 else {}
        return dict(shots=len(A), **start, during_run_mm=float(A[:, 0].mean() - N[:, 0].mean()), after_mm=float(A[:, 1].mean() - N[:, 1].mean()), z=[round(float(v), 1) for v in z])

    def _start(self, R, rng):
        """How long after the ball began to run does this goalie begin to race? The rise of his movement, drawn back to zero.
        low, high: with other shots it could have been this. The first 4 mm of the ball's run are not seen, so the real time is
        about one picture (0.03 s) longer."""
        D = np.array([(self._moved(p, j, d) - np.mean([self._moved(p, int(a), d) for a in rng.integers(6, max(7, j - 8), 12)], 0)).mean(1) for p, j, d in R])

        def begins(D):
            m = D.mean(0) - D.mean(0)[:4].mean()
            if m.max() < .008:
                return np.nan
            k = np.linspace(0, 9, 181)
            c = np.interp(k, np.arange(10), m)
            a, b = (k[np.argmax(c >= q * m.max())] for q in (.25, .75))
            return max(0, a - (b - a) / 2) / HZ
        b = [begins(D[rng.integers(0, len(D), len(D))]) for _ in range(300)]
        b = [x for x in b if np.isfinite(x)]
        t = begins(D)
        return dict(starts=float(t), starts_low=float(np.percentile(b, 5)), starts_high=float(np.percentile(b, 95))) if np.isfinite(t) and len(b) > 200 else {}

    # ------------------------------------------------------------ scores
    def cover(self, P=None):
        """Goal coverage: share of the goal that is closed, where places that are shot at more often count more"""
        a, n = [], []
        for p in P or self.p:
            i = (p.t > .3) & (p.t < p.end)
            if i.sum() >= 10:
                a.append(((room(p.g, p.m, SPOTS)[i] <= 0) * SHOTS).sum(1).mean())
                n.append(i.sum())
        return float(np.average(a, weights=n)) if a else np.nan

    def known(self, P=None, moments=1200, reps=3, seed=0):
        """How much does it help to know this goalie? -> open goal for a shooter who shoots anywhere, and what the habits add to it.
        Tried on possessions that were not used for learning, and always learned from the same number of moments: only so
        can goalies be compared."""
        B = []
        for p in P or self.p:
            i, y = self._moments(p)
            if len(i) >= 10:
                B.append((self.picture(p)[i], y))
        if len(B) < 4:
            return np.nan, np.nan
        rng, r, n = np.random.default_rng(seed), [], min(5, len(B))
        for _ in range(reps):
            f = rng.permutation(len(B)) % n
            for k in range(n):
                X, Y = (np.concatenate([b[j] for b, q in zip(B, f) if q != k]) for j in (0, 1))
                j = rng.choice(len(X), min(moments, len(X)), replace=False)
                for b, q in zip(B, f):
                    if q == k:
                        y, pr = b[1][::2], self.forecast(b[0][::2], (X[j], Y[j]), k=25)
                        if pr is None:
                            return np.nan, np.nan
                        r.append((len(y), y.mean(), y[np.arange(len(y)), pr.argmax(1)].mean()))
        r = np.array(r)
        a, b = (r[:, 1:] * r[:, :1]).sum(0) / r[:, 0].sum()
        return float(a), float(b - a)

    def chase(self, P=None):
        """The race: how far (mm) goalkeeper and man are carried towards the shot 0.27 s after the ball began to run, more than
        they move anyway. And on how many of the shots he clearly goes along, with the share that looks so by chance."""
        rng, D, go, usual = np.random.default_rng(0), [], [], []
        for p, j, d in self.runs(P):
            U = np.array([self._moved(p, int(a), d) for a in rng.integers(6, max(7, j - 8), 12)])
            q, U = self._moved(p, j, d) - U.mean(0), U - U.mean(0)
            D.append(1000 * (q[8] - q[3]).mean())
            go.append(q.max(1)[9] - q.max(1)[3] > .02)
            usual += [u.max(1)[9] - u.max(1)[3] > .02 for u in U]
        return (float(np.mean(D)), float(np.mean(go)), float(np.mean(usual)), len(D)) if len(D) >= 5 else (np.nan, np.nan, np.nan, len(D))

    def adaption(self, half=4, pause=1500, seed=0):
        """Is a spot closed more after it was shot at often? In points of closed time, for a spot that lately got twice its usual
        share of the shots. chance: the same shots in another order (95 of 100 are smaller than this). Needs p.spot."""
        C, places = [], self.free(self.p[0]).shape[1]
        for p in self.p:
            i = (p.t > .3) & (p.t < p.end)
            C.append((self.free(p)[i] <= 0).mean(0) if i.sum() >= 20 else np.full(places, np.nan))
        seq = np.array([-1 if p.spot is None else p.spot for p in self.p])
        at = np.where(seq >= 0)[0]
        if len(at) < 8:
            return None
        C = np.array(C) - np.nanmean(C, 0)
        base = np.bincount(seq[at], minlength=places) / len(at)

        def slope(seq):
            w, X, Y = np.zeros(places), [], []
            for k, p in enumerate(self.p):
                if k and p.t0 - self.p[k - 1].t0 > pause:
                    w[:] = 0
                if w.sum() > 1.5 and np.isfinite(C[k]).all():
                    X.append(w / w.sum() - base)
                    Y.append(C[k])
                if seq[k] >= 0:
                    w *= .5 ** (1 / half)
                    w[seq[k]] += 1
            if len(X) < 8:
                return np.nan
            X = np.array(X) - np.mean(X, 0)
            return (X * np.array(Y)).sum() / max((X ** 2).sum(), 1e-9)
        rng, a, null = np.random.default_rng(seed), slope(seq), []
        for _ in range(200):
            q = seq.copy()
            q[at] = seq[rng.permutation(at)]
            null.append(slope(q))
        if not np.isfinite(a):
            return None
        mid, wide = np.mean(null), 1.645 * np.std(null)
        return dict(closer=float((a - mid) / places), chance=float(wide / places), shots=len(at), seen=bool(abs(a - mid) > 1.2 * wide))

    def scores(self):
        """Points from 0 to 100, 50 = the average of the goalies measured so far. Few possessions pull a score towards 50.
        low, high: with other possessions it would have been in here 9 times out of 10."""
        P = [p for p in self.p if len(self._moments(p)[0]) >= 10]
        if len(P) < ENOUGH:
            return None

        def raw(P, reps=3):
            a, gain = self.known(P, reps=reps)
            return np.array([self.cover(P), gain, self.chase(P)[0], a + gain])
        x = raw(P)
        J = np.array([raw([p for k, p in enumerate(P) if k % 6 != j], 2) for j in range(6)])       # leave a sixth out, six times
        se = np.sqrt(5 / 6 * ((J - J.mean(0)) ** 2).sum(0))
        out = {}
        for i, (k, better) in enumerate((("cover", 1), ("random", -1), ("race", 1), ("total", -1))):
            out[k] = points(x[i], se[i], *SCALE[k], better)
        out["race"].update(zip(("goes", "usual", "shots"), self.chase(P)[1:]))
        out["adaption"] = self.adaption()
        return out

    def reads(self, how_many=3):
        """The clearest signs that a spot will be open. -> rules, how well such rules held on possessions not used to find them, usual share"""
        q = self.table()
        if q is None or len(np.unique(q[2])) < ENOUGH:
            return [], None, None
        S, Y, I = q
        ids = np.unique(I)
        held = []
        for h in (0, 1):                                     # find them in one half, try them in the other
            a = np.isin(I, ids[h::2])
            for r in self.best_rules(S[a], Y[a], I[a], max(5, len(ids) // 6), 3)[:6]:
                m = S[~a][:, list(r[4])].all(1)
                if m.sum() >= HZ:
                    held.append(Y[~a][m, r[5]].mean())
        out = []
        for r in self.best_rules(S, Y, I, max(8, len(ids) // 4)):
            m = S[:, list(r[4])].all(1)
            if any(o["spot"] == r[5] + 1 and (m & o["m"]).sum() > .4 * min(m.sum(), o["m"].sum()) for o in out):
                continue                                     # nearly the same moments as a better one
            out.append(dict(signs=self.words(r[4]), rule=list(r[4]), spot=r[5] + 1, open=float(r[1]), possessions=r[2], seconds=round(r[3]), usually=float(Y[:, r[5]].mean()), m=m))
            if len(out) == how_many:
                break
        for o in out:
            del o["m"]
        return out, float(np.mean(held)) if held else None, float(Y.mean())

    def test(self, folds=5, seed=0):
        """Can he be read at all? Every possession is forecast from the others only. Share of open spots for three shooters:
        one always takes the spot that is open most, one shoots at the widest hole he sees, one knows the habits."""
        B = []
        for p in self.p:
            i, y = self._moments(p)
            if len(i) >= 10:
                B.append((self.picture(p)[i], y, self.free(p)[i]))
        if len(B) < ENOUGH:
            return None
        f = np.random.default_rng(seed).permutation(len(B)) % folds
        got = []
        for k in range(folds):
            book = tuple(np.concatenate([b[j] for b, q in zip(B, f) if q != k]) for j in (0, 1))
            for b, q in zip(B, f):
                if q == k:
                    y, n = b[1], np.arange(len(b[1]))
                    pr = self.forecast(b[0], book)
                    best = pr.max(1)
                    sure = best >= np.quantile(best, .9)
                    got.append((len(n), y.mean(), y[:, book[1].mean(0).argmax()].mean(), y[n, b[2].argmax(1)].mean(), y[n, pr.argmax(1)].mean(), y[n, pr.argmax(1)][sure].mean()))
        got = np.array(got)
        v = (got[:, 1:] * got[:, :1]).sum(0) / got[:, 0].sum()
        return dict(zip(("any_spot", "same_spot", "widest_hole", "habits", "habits_best_moments"), (round(float(x), 3) for x in v)))


# ---------------------------------------------------------------------------------------------------- how open is it now?
USUAL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "usual.npz")
_usual = {}


def gather(source, path=USUAL, many=16000, seed=0):
    """Makes usual.npz: what usually happened next, from all goalies together. source: possessions.npz of measured videos"""
    X, Y = [], []
    for p, _, _ in load(source):
        i = np.where((p.t > .3) & (p.t < p.end))[0]
        y = np.c_[tuple(arrives_open(p, ways=w)[i] for w in (STRAIGHT, DIAGONAL))]
        ok = np.isfinite(y).all(1)
        X.append(picture(p)[i][ok])
        Y.append(y[ok] > 0)
    X, Y = np.concatenate(X), np.concatenate(Y)
    j = np.random.default_rng(seed).permutation(len(X))[:many]
    np.savez_compressed(path, x=np.round(np.clip(X[j], -30, 30) * 1000).astype(np.int16), y=np.packbits(Y[j], axis=1))


def usual(ways=STRAIGHT):
    """-> moments of all goalies and what was open then"""
    if not _usual:
        z = np.load(USUAL)
        x, y = z["x"].astype(np.float32) / 1000, np.unpackbits(z["y"], axis=1).astype(np.float32)
        n = len(STRAIGHT.goal)
        _usual.update({id(STRAIGHT): (x, y[:, :n]), id(DIAGONAL): (x, y[:, n:n + len(DIAGONAL.goal)])})
    return _usual[id(ways)]


def outlook(goalie, now, ways=STRAIGHT):
    """How likely is each spot open for a shooter who decides now? From the first second on: at first it is what goalies usually do
    from such a position, and with every possession this goalie himself counts more. Better than either of the two alone."""
    all_, own = goalie.forecast(now, usual(ways), 70), goalie.forecast(now, ways=ways)
    n = len(goalie.p) if own is not None else 0
    return all_ if own is None else (n * own + OWN * all_) / (n + OWN)


# ---------------------------------------------------------------------------------------------------- keeping them
def save(path, rows):
    """All possessions in one small file, so that they can be looked at again without the video. rows: (possession, goalie, shooter)"""
    P = [r[0] for r in rows]
    small = lambda v: np.round(np.clip(v, -3.2, 3.2) * 1e4).astype(np.int16)                    # a tenth of a millimetre is enough
    way = np.concatenate([np.zeros((0, 3))] + [np.array(p.way, float).reshape(-1, 3) for p in P])
    np.savez_compressed(path, names=np.array([[r[1] or "", r[2] or ""] for r in rows]).reshape(-1, 2),
                        head=np.array([(p.rod, p.t0, p.t[0], len(p.t), p.end, p.hit, p.last, p.shot, -1 if p.goal is None else p.goal, np.nan if p.entry is None else p.entry, len(p.way))
                                       for p in P], float).reshape(-1, 11),
                        track=small(np.concatenate([np.zeros((0, 4))] + [np.c_[p.g, p.m, p.b] for p in P])), way=small(way[:, 1:]), way_t=way[:, 0].astype(np.float32))


def load(path):
    """-> list of (possession, goalie, shooter)"""
    z, out, a, b = np.load(path), [], 0, 0
    track, way, names = z["track"] / 1e4, np.c_[z["way_t"].astype(float), z["way"] / 1e4], z["names"]
    for (rod, t0, first, n, end, hit, last, shot, goal, entry, w), (g, s) in zip(z["head"], names):
        q, a = track[a:a + int(n)], a + int(n)
        p = Possession(int(rod), t0, first + np.arange(int(n)) / HZ, q[:, 0], q[:, 1:3], q[:, 3], bool(shot), end, hit, [tuple(v) for v in way[b:b + int(w)]], last)
        b += int(w)
        p.goal, p.entry = None if goal < 0 else bool(goal), None if np.isnan(entry) else entry
        out.append((p, str(g), str(s)))
    return out
