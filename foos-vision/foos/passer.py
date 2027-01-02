"""Reading a passer: which ways do the passes of a 5-rod take, what stops them, and does the player use what the other 5-rod shows?
The shots at goal from the 5-rod are counted as well. Places and words as in fiverod.py."""
import numpy as np
from .fiverod import AT, CLEAR, EDGES, FIGS, LATER, WAYS, WHY, Blocker, judge, picture
from .goalie import ENOUGH, HZ
from .shooter import _range

ENDS = ("caught", "5-rod", "lost later")
USUAL = dict(zip(ENDS, (.47, .37, .16)))                     # what became of 671 passes in five videos
MIDDLE = -.20                                                # m: a shot hit further in than this comes from the middle, not from the passing place
LATE = 10                                                    # s: the rules allow no more on the 5-rod


class Passer:
    def __init__(self, name=""):
        self.name, self.p, self.against = name, [], []

    def add(self, p, blocker=None):
        self.p.append(p)
        self.against.append(blocker)

    def played(self):
        """[(hold, blocker, what became of it)] after results() has been called for the holds"""
        return [(p, b, j) for p, b in zip(self.p, self.against) for j in [judge(p)] if j]

    @staticmethod
    def book(p, B):
        """What this defender does in all other holds, or None if that is too little"""
        if B is None or len(B.p) <= ENOUGH:
            return None
        if getattr(B, "_kept", (0,))[0] != len(B.p):
            K = [(q, picture(q)[i], y) for q in B.p for i, y in [B._moments(q)] if len(i) >= 10]
            B._kept = len(B.p), K
        K = [k for k in B._kept[1] if k[0] is not p]
        return (np.concatenate([k[1] for k in K]), np.concatenate([k[2] for k in K])) if len(K) >= ENOUGH else None

    @classmethod
    def expect(cls, p, B):
        """How likely was each way to be open when he decided? -> (at that moment, usually) or None"""
        book = cls.book(p, B)
        if book is None:
            return None
        k = int(np.searchsorted(p.t, p.end))
        f = B.forecast(picture(p)[np.clip(k - np.array([12, 10, 9, 8]), 0, len(p.t) - 1)], book)
        return None if f is None else (f.mean(0), book[1].mean(0))

    def reading(self, S):
        """Points (share of open ways) that his choice is worth more than any way at any moment. possible: what the best way was worth"""
        R = []
        for p, b, j in S:
            e = self.expect(p, b) if j["kind"] == "pass" and j["way"] < 3 else None
            if e is not None:
                f, usual = e
                k = j["way"]
                R.append((f[k] - f.mean(), usual[k] - usual.mean(), f.max() - f.mean(), f[k] >= f.max()))
        if len(R) < 5:
            return dict(passes=len(R))
        R = np.array(R, float)
        return dict(passes=len(R), gain=float(R[:, 0].mean()), se=float(R[:, 0].std(ddof=1) / np.sqrt(len(R))), habits=float(R[:, 1].mean()), possible=float(R[:, 2].mean()), best=int(R[:, 3].sum()))

    @staticmethod
    def timing(S):
        """Is the line of the pass open more often than at any other moment of the same hold? At the decision, at the hit, when it gets there"""
        o = []
        for p, _, j in S:
            i = (p.t > .3) & (p.t < p.end)
            if j["kind"] == "pass" and i.sum() >= 10:
                usual = (np.abs(j["side"] * p.d[i][:, None] + FIGS - j["x"]).min(1) > CLEAR).mean()
                o.append((usual, j["was_open"][0], j["was_open"][2], j["was_open"][3]))
        return dict(zip(("usual", "decision", "hit", "there"), (round(float(v), 3) for v in np.mean(o, 0))), passes=len(o)) if len(o) >= 5 else dict(passes=len(o))

    @staticmethod
    def tell_tale(S, before=.3, from_=.02):
        """Does the own 3-rod give the pass away? How far it moved before the hit: on lane passes, on wall passes (mm)"""
        m = [[], []]
        for p, _, j in S:
            if j["kind"] == "pass" and j["way"] < 2:
                c = lambda t: j["side"] * np.interp(j["time"] + t, p.t, p.c)
                m[j["way"]].append(1000 * (c(-from_) - c(-before)))
        if min(map(len, m)) < 5:
            return None
        wall, lane = map(np.array, m)
        se = np.sqrt(wall.var(ddof=1) / len(wall) + lane.var(ddof=1) / len(lane))
        return dict(lane=float(lane.mean()), wall=float(wall.mean()), seen=bool(lane.mean() - wall.mean() > max(8, 2.5 * se)))

    def habits(self, seed=0):
        rng, S = np.random.default_rng(seed), self.played()
        P = [j for _, _, j in S if j["kind"] == "pass"]
        shots = [j for _, _, j in S if j["kind"] == "shot"]
        n = len(P)
        out = dict(name=self.name, holds=len(self.p), passes=n, enough=n >= ENOUGH, rolled_away=len(self.p) - len(S))
        out["shots"] = dict(shots=len(shots), goals=sum(j["end"] == "goal" for j in shots))
        for k, L in (("from_pass_place", [j for j in shots if j["at"] < MIDDLE]), ("from_middle", [j for j in shots if j["at"] >= MIDDLE])):
            out["shots"][k] = dict(shots=len(L), goals=sum(j["end"] == "goal" for j in L))
        out["shots"].update(zip(("low", "high"), _range(out["shots"]["goals"], len(shots))))
        if n < 3:
            return out
        end, way = np.array([j["end"] for j in P]), np.array([j["way"] for j in P])
        out["ends"] = []
        for e in ENDS:
            k = int((end == e).sum())
            out["ends"].append(dict(end=e, times=k, share=k / n, usual=USUAL[e], **dict(zip(("low", "high"), _range(k, n)))))
        out["ways"] = []
        for i, w in enumerate(WAYS + ("middle",)):
            q = [j for j in P if j["way"] == i]
            c = sum(j["end"] == "caught" for j in q)
            out["ways"].append(dict(way=w, passes=len(q), caught=c, **dict(zip(("low", "high"), _range(c, len(q)))), why={r: sum(j["why"] == r for j in q) for r in WHY + LATER}))
        # --- habits: what could the defender learn about him?
        t = np.array([j["time"] for j in P])
        out["when"] = dict(zip(("p10", "p25", "p50", "p75", "p90"), (round(float(v), 1) for v in np.percentile(t, [10, 25, 50, 75, 90]))))
        out["too_late"] = int((t > LATE).sum())
        out["starts_at"] = [round(float(v), 3) for v in np.percentile([j["start"] for j in P], [25, 50, 75])]
        out["run_up"] = float(np.median([j["run"] for j in P]))
        two = way[way < 2]
        if len(two) >= 8:
            k = int(max((two == 0).sum(), (two == 1).sum()))
            sim = rng.binomial(len(two), .5, 4000)
            out["favourite"] = dict(way=WAYS[int((two == 1).sum() > (two == 0).sum())], share=k / len(two), sure=bool((np.maximum(sim, len(two) - sim) >= k).mean() < .03))
        near = np.array([S[i + 1][0].t0 - S[i][0].t0 < 400 for i in range(len(S) - 1)] + [False])
        L = np.array([j["way"] if j["kind"] == "pass" else -1 for _, _, j in S])
        pair = near[:-1] & (L[:-1] >= 0) & (L[1:] >= 0) if len(L) > 1 else np.zeros(0, bool)
        if pair.sum() >= 5:
            wall = L == 0
            null = []
            for _ in range(1000):
                q = wall.copy()
                q[L >= 0] = rng.permutation(wall[L >= 0])
                null.append((q[:-1] == q[1:])[pair].mean())
            same, null = (wall[:-1] == wall[1:])[pair].mean(), np.array(null)
            out["again"] = dict(same=float(same), chance=float(null.mean()), sure=bool(min((null >= same).mean(), (null <= same).mean()) < .02), pairs=int(pair.sum()))
        out["reading"], out["timing"], out["tell"] = self.reading(S), self.timing(S), self.tell_tale(S)
        return out

    def rows(self):
        """One line per pass or shot, for a table"""
        o = []
        for p, b, j in self.played():
            e = self.expect(p, b)
            f, w = e[0] if e else None, j["way"]
            o.append(dict(seconds=round(p.t0 + j["time"], 2), passer=self.name, defender=b.name if b else "", rod=p.rod, kind=j["kind"], waited=round(j["time"], 2), run_up=round(j["run"], 2), starts_at_mm=round(1000 * j["start"]),
                          hit_at_mm=round(1000 * j["at"]), meets_5_rod_at_mm=round(1000 * j["x"]), way=(WAYS + ("middle",))[w], result=j["end"], why=j["why"], room_mm=round(1000 * j["room"]),
                          open_expected="" if f is None or w > 2 else round(float(f[w]), 2), open_average="" if f is None else round(float(f.mean()), 2), best_way="" if f is None else WAYS[int(f.argmax())]))
        return o
