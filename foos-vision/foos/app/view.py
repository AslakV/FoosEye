"""The table and one moment on it as plain numbers. Drawing, replays and saved games use only this, not the tracker."""
import numpy as np
from ..table import Camera, load_profile


class Rod:
    def __init__(self, i, spec, y, z, team, foot):
        self.i, self.name, self.side, self.y, self.z, self.team = i, spec["name"], spec["side"], y, z, team
        self.forward = -1 if spec["side"] == "L" else 1
        n = spec["figures"]
        self.off = (np.arange(n) - (n - 1) / 2) * spec["pitch"]
        self.foot = np.asarray(foot, float)[:n]


class Table:
    """Camera, measures and teams: turns places on the table into places in the picture"""
    def __init__(self, cam, prof, team, feet=None):
        self.cam, self.prof, self.team = cam, prof, team     # team: {'L': 'blue', 'R': 'red'}
        self.rods = [Rod(i, r, (3.5 - i) * prof["rod_spacing"], prof["rod_height"], team[r["side"]], feet[i] if feet is not None else np.zeros(r["figures"]))
                     for i, r in enumerate(prof["rods"])]
        self.names = [r.name for r in self.rods]

    @classmethod
    def of(cls, tr):
        return cls(tr.cam, tr.prof, dict(tr.team), [r.foot.copy() for r in tr.rods])

    def scaled(self, w, h):
        """The same view for a smaller or bigger picture"""
        t = Table.__new__(Table)
        t.__dict__.update(self.__dict__)
        t.cam = Camera(self.cam.p, w, h)
        return t

    def px(self, x, y, z=0.0):
        """-> place in the picture"""
        return self.cam.project(np.array([x, y, z], float))

    def sides(self):
        """Both teams as their players stand in the picture: (left, right)"""
        a, b = (self.px(x, 0, self.prof["rod_height"])[0] for x in (-.4, .4))
        L, R = self.team["L"], self.team["R"]
        return (L, R) if a <= b else (R, L)

    def data(self):
        return dict(camera=[float(v) for v in self.cam.p], width=self.cam.w, height=self.cam.h, team=self.team, profile=self.prof,
                    feet=[[round(float(v), 5) for v in r.foot] for r in self.rods])

    @classmethod
    def load(cls, d):
        return cls(Camera(d["camera"], d["width"], d["height"]), d.get("profile") or load_profile(), d["team"], d["feet"])

    def figures(self, s):
        """For every rod: feet and heads of its figures in the picture, or None. s: one moment"""
        p, out = self.prof, []
        for r, q in zip(self.rods, s["rods"]):
            if q[0] is None:
                out.append(None)
                continue
            a, X, n = np.radians(q[1]), q[0] + r.off, len(r.off)
            f = np.c_[X + r.foot, np.full(n, r.y + r.forward * p["foot_length"] * np.sin(a)), np.full(n, r.z - p["foot_length"] * np.cos(a))]
            h = np.c_[X, np.full(n, r.y - r.forward * p["head_length"] * np.sin(a)), np.full(n, r.z + p["head_length"] * np.cos(a))]
            out.append((self.cam.project(f), self.cam.project(h)))
        return out


def _list(v):
    return None if v is None else [float(x) for x in v]


def moment(s):
    """One moment out of the big answer of Session.step"""
    b, c, q, p, w = s["ball"], s.get("possession"), s.get("scout"), s.get("path"), s.get("ways")
    return dict(t=s["t"], ball=(b["x"], b["y"]) if b["seen"] else None, speed=b["speed"] if b["seen"] else None, missing=b["missing"], last=b["last"],
                rods=[(r["slide"], r["angle"], bool(r["hand"]), r["slide_conf"]) for r in s["rods"]], reach=bool(s["reach_in"]),
                pos=(c["rod"], c["seconds"], bool(c["control"])) if c else None,
                way=dict(points=p["points"], end=p["end"], meets=p["first_in_way"]) if p else None,
                goalie=dict(rod=q["rod"], now=_list(q["now"]), soon=_list(q["soon"]), known=q["known"], diagonal={k: _list(v) for k, v in q["diagonal"].items()}) if q else None,
                ways=dict(rod=w["rod"], side=int(w["side"]), now=_list(w["now"]), soon=_list(w["soon"]), known=w["known"]) if w else None,
                score=dict(s["score"]), sets=dict(s["sets"]), phase=dict(s["phase"]))


def steady(m, near, wide=.2):
    """The same moment with a calm forecast: the mean of the measured moments up to 0.2 s before and after it. near: these moments.
    So the bars rise and sink instead of jumping, and the graph fades in and out ("show") instead of blinking when the ball is
    hidden for a moment."""
    if m is None:
        return None
    m = dict(m, **_line(m, near))
    near = [(max(1 - abs(q["t"] - m["t"]) / wide, .05), q) for q in near if abs(q["t"] - m["t"]) <= wide]

    def calm(k, same):
        """k: goalie (3-rod) or ways (5-rod). same: what must not change in between, for example the rod"""
        G = [(w, q[k]) for w, q in near if q.get(k) and q[k]["soon"]]
        if not G:
            return None, None
        now = m.get(k) or max(G, key=lambda v: v[0])[1]
        G = [(w, g) for w, g in G if all(g[v] == now[v] for v in same)]
        if not G:
            return None, None
        mean = lambda f: (lambda L: [float(v) for v in np.average([v for _, v in L], 0, [w for w, _ in L])] if L else None)([(w, f(g)) for w, g in G if f(g)])
        return dict(G[-1][1], now=mean(lambda g: g["now"]), soon=mean(lambda g: g["soon"]), show=min(1.0, 2 * len(G) / len(near))), mean
    g, mean = calm("goalie", ("rod",))
    if g:
        side = mean(lambda g: g["diagonal"] and g["diagonal"]["soon"])
        g["diagonal"] = dict(now=g["diagonal"]["now"], soon=side) if side else None
    return dict(m, goalie=g, ways=calm("ways", ("rod", "side"))[0])


def _line(m, near, hold=.35):
    """The line of where the ball is going, without flashes: not for a single picture, and it fades instead of vanishing at once"""
    L = [q for q in near if -hold < q["t"] - m["t"] < .15 and q["way"] and q["way"]["end"]]
    if m["way"] and m["way"]["end"]:
        return dict(line=1.0) if len(L) > 1 else dict(line=0.0)
    L = [q for q in L if q["t"] <= m["t"]]
    if len(L) < 2:
        return dict(line=0.0)
    return dict(way=L[-1]["way"], line=float(np.clip(1.25 * (1 - (m["t"] - L[-1]["t"]) / hold), 0, 1)))


def between(a, b, t):
    """The moment t between two measured ones. A fast camera gives more pictures than can be measured."""
    if a is None or b is None or b["t"] <= a["t"]:
        return a or b
    f = float(np.clip((t - a["t"]) / (b["t"] - a["t"]), 0, 1))
    o = dict(a if f < .5 else b, t=t)
    if b["t"] - a["t"] > .3:
        return o
    mix = lambda u, v: u + f * (v - u)
    o["ball"] = (mix(a["ball"][0], b["ball"][0]), mix(a["ball"][1], b["ball"][1])) if a["ball"] and b["ball"] else o["ball"] if f in (0, 1) else None
    turn = lambda u, v: u + f * ((v - u + 180) % 360 - 180)
    o["rods"] = [p if p[0] is None or q[0] is None else (mix(p[0], q[0]), turn(p[1], q[1]), q[2], q[3]) for p, q in zip(a["rods"], b["rods"])]
    if a["pos"] and b["pos"] and a["pos"][0] == b["pos"][0]:
        o["pos"] = (a["pos"][0], mix(a["pos"][1], b["pos"][1]), b["pos"][2])
    return o
