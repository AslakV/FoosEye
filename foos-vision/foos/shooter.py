"""Reading a shooter: where do the shots of a 3-rod go, why do they fail, and does the shooter use what the goalie shows?

No AI: the way of the ball after the hit is compared with where the defenders stood. Places as in goalie.py: seen from the
shooter, 1 = post nearest to him ... 5 = far post.

  results    which possessions ended in a goal? (from the events of the game)
  judge      one shot: where it went, who stopped it, and how that way was closed
  Shooter    all shots of one player: places, reasons, habits, and how well he reads the goalie
"""
import cv2
import numpy as np
from .goalie import ENOUGH, FLY, FOOT, HZ, NAMES, SEE, SPOTS, in_points, picture, points, room

STOPS = FOOT + .01725 + .006                                 # m: a ball this close to the middle of a foot touches it
WHY = ("already closed", "closed before the hit", "the goalie got there", "beside the goal", "unclear")
SAID = ("Already closed at the decision", "Closed just before the hit", "The goalie got there after the start", "Beside the goal", "Cannot be told")
# the 14 shooters of five videos with 15 shots or more: average, and how far shooters really differ (see SCALE in goalie.py)
SCALE = dict(reading=(.030, .046), quick=(.188, .040))
CHANCE = .75                                                 # a good chance: open 3 times out of 4 when it looked like this


def results(P, log):
    """Marks every possession of P that ended in a goal: p.goal, and p.entry = where the ball went in (m from the centre)"""
    G = [e for e in log if e["kind"] == "GOAL" and not e.get("own_goal") and e.get("counted") is not False]
    for p in P:
        g = next((e for e in G if e.get("rod") == p.rod and -.4 < e["t"] - p.t0 - p.last < 1.5), None)
        p.goal = g is not None
        p.entry = g["entry_cm"] / 100 if g and g.get("entry_cm") is not None else None


# ---------------------------------------------------------------------------------------------------- one shot
def flight(p):
    """The ball after the hit. -> None if hardly seen, else when and where it was hit, where it was first seen on its own
    (that is the way it took), and where it was farthest forward. far = None: it never went forward, a ball that got away."""
    w = [q for q in p.way if q[0] >= p.last - .05]
    if len(w) < 3:
        return None
    h = max([0] + [i for i, q in enumerate(w) if q[0] <= p.last + .02 and q[2] < .085])
    far = None
    for i in range(h + 1, len(w)):
        if w[i][0] - w[h][0] > .55:
            break
        if far is None:
            if w[i][2] > .09:
                far = i
            elif w[i][2] < -.06:
                break
        elif w[i][2] > w[far][2] + .003 and w[i][0] - w[far][0] < .25:
            far = i
        else:
            break
    return dict(hit=w[h], first=w[h + 1] if far else None, far=w[far] if far else None)


def judge(p):
    """-> dict(who, why, line, spot) or None if this was no shot.
    who: goal, 2-rod, goalkeeper, beside, unclear. why: one of WHY. line: where the ball went through or met the defence."""
    f = flight(p)
    if p.goal:
        first = f and f["far"] and f["first"]
        line = first[1] if first and first[2] < .36 and abs(first[1]) < .1 else p.entry
        at = next((v for v in (p.entry, line, float(np.interp(p.last, p.t, p.b))) if v is not None))
        return dict(who="goal", why="goal", line=line, spot=int(np.abs(SPOTS - at).argmin()))
    if not p.shot or f is None or f["far"] is None or abs(f["hit"][1]) > .15:       # at the side wall: it got away
        return None
    (th, u0, _), (_, line, _), (_, u, y) = f["hit"], f["first"], f["far"]
    side = abs(u - u0) / max(y - .05, .03) > .45 and abs(u) > .112                  # sent sideways: it was stopped where it was hit
    if side:
        line = u0
    out = lambda who, why: dict(who=who, why=why, line=float(line), spot=int(np.abs(SPOTS - line).argmin()))
    if not side and y >= .25 and .112 <= abs(u) < .18:
        line = u
        return out("beside", "beside the goal")

    def closed(t):
        """2-rod, goalkeeper: does he stop a ball that is hit at t?"""
        m = [abs(np.interp(t + FLY[0], p.t, p.m[:, c]) - line) for c in (0, 1)]
        return min(m) < STOPS, abs(np.interp(t + FLY[1], p.t, p.g) - line) < STOPS
    th += .01
    at = [closed(th + q) for q in (-.03, 0, .03)]
    two, one = any(q[0] for q in at), any(q[1] for q in at)
    k = 0 if two and (y < .27 or not one) else 1 if one else None
    if k is None or (side and k == 1 and y < .25):
        return out("unclear", "unclear")
    before, start, end = (closed(t)[k] for t in (p.end - SEE, p.end, min(p.end + .12, th)))
    return out(("2-rod", "goalkeeper")[k], "the goalie got there" if not end else WHY[0] if before else WHY[1])


# ---------------------------------------------------------------------------------------------------- one shooter
def _range(k, n, z=1.645):
    """k of n: the share could really be from ... to (9 of 10 times)"""
    if not n:
        return 0.0, 1.0
    c, h = (k / n + z * z / 2 / n) / (1 + z * z / n), z * np.sqrt(k / n * (1 - k / n) / n + z * z / 4 / n / n) / (1 + z * z / n)
    return float(c - h), float(c + h)


class Shooter:
    def __init__(self, name=""):
        self.name, self.p, self.against = name, [], []

    def add(self, p, goalie=None):
        self.p.append(p)
        self.against.append(goalie)

    def shots(self):
        """[(possession, goalie, what became of it)] after results() has been called for the possessions"""
        out = []
        for p, g in zip(self.p, self.against):
            j = judge(p)
            p.spot = j["spot"] if j else None
            if j:
                out.append((p, g, j))
        return out

    # ------------------------------------------------------------ does he read the goalie?
    @staticmethod
    def book(p, G):
        """What this goalie does in all other possessions, or None if that is too little"""
        if G is None or len(G.p) <= ENOUGH:
            return None
        if getattr(G, "_kept", (0,))[0] != len(G.p):
            K = []
            for q in G.p:
                i, y = G._moments(q)
                K.append((q, picture(q)[i], y) if len(i) >= 10 else None)
            G._kept = len(G.p), [k for k in K if k]
        K = [k for k in G._kept[1] if k[0] is not p]
        return (np.concatenate([k[1] for k in K]), np.concatenate([k[2] for k in K])) if len(K) >= ENOUGH else None

    @classmethod
    def expect(cls, p, G):
        """How likely was each spot to be open when he decided? -> (at that moment, usually) or None"""
        book = cls.book(p, G)
        if book is None:
            return None
        j = int(np.searchsorted(p.t, p.end))
        f = G.forecast(picture(p)[np.maximum(0, j - np.array([12, 10, 9, 8]))], book)
        return None if f is None else (f.mean(0), book[1].mean(0))

    def chances(self, S):
        """Good chances before the shot: a spot that is open 3 times out of 4 when it looks like this. How long, and were they taken?"""
        had, all_, taken, ever = [], [], [], []
        for p, G, j in S:
            e, i = self.expect(p, G), np.where((p.t > .3) & (p.t < p.end - .25))[0][::3]
            if e is None or len(i) < 5:
                continue
            f = G.forecast(picture(p)[i], self.book(p, G)).max(1) >= CHANCE
            had.append(f.sum() * 3 / HZ)
            all_.append(len(i) * 3 / HZ)
            ever.append(f.any())
            taken.append(e[0][j["spot"]] >= CHANCE)
        n = len(had)
        return dict(shots=n, seconds=float(np.mean(had)), of=float(np.mean(all_)), had_one=int(np.sum(ever)), taken=int(np.sum(taken))) if n >= 5 else dict(shots=n)

    def reading(self, S):
        """Points (share of open goal) that his choice is worth more than shooting anywhere at any moment"""
        R = []
        for p, G, j in S:
            e = self.expect(p, G)
            if e is not None:
                f, usual = e
                k = j["spot"]
                R.append((f[k] - f.mean(), usual[k] - usual.mean(), f.max() - f.mean(), f[k] >= f.max(), id(G), p.t0, j["who"] == "goal"))
        if len(R) < 5:
            return dict(shots=len(R))
        R = np.array(R, float)
        x = R[:, 0]
        o = dict(shots=len(R), gain=float(x.mean()), se=float(x.std(ddof=1) / np.sqrt(len(x))), weak_spots=float(R[:, 1].mean()), moment=float((x - R[:, 1]).mean()),
                 possible=float(R[:, 2].mean()), best=int(R[:, 3].sum()), best_goals=int((R[:, 3] * R[:, 6]).sum()), other_goals=int(((1 - R[:, 3]) * R[:, 6]).sum()))
        o.update(points(o["gain"], o["se"], *SCALE["reading"]))
        early, late = [], []
        for g in np.unique(R[:, 4]):                         # does he learn a goalie? first against second half of the shots at him
            q = R[R[:, 4] == g]
            q = q[np.argsort(q[:, 5]), 0]
            if len(q) >= 6:
                early += list(q[:len(q) // 2])
                late += list(q[-(len(q) // 2):])
        if early:
            o.update(early=float(np.mean(early)), late=float(np.mean(late)), learns_se=float(np.sqrt((np.var(early) + np.var(late)) / len(early))))
        return o

    @staticmethod
    def follow(S):
        """Has the goalie lately (last three possessions) left a spot open more than he usually does? Does the shooter go there?"""
        v, keep = [], {}
        for p, G, j in S:
            if G is None or len(G.p) < 6:
                continue
            if id(G) not in keep:
                C = np.array([(room(q.g, q.m, SPOTS)[(q.t > .3) & (q.t < q.end)] > 0).mean(0) if ((q.t > .3) & (q.t < q.end)).sum() >= 20 else np.full(5, np.nan) for q in G.p])
                keep[id(G)] = C - np.nanmean(C, 0)
            k = next((i for i, q in enumerate(G.p) if q is p), 0)
            c = keep[id(G)][max(0, k - 3):k]
            if len(c) and np.isfinite(c).any():
                c = np.nanmean(c, 0)
                v.append(c[j["spot"]] - c.mean())
        return dict(shots=len(v), gain=float(np.mean(v)), se=float(np.std(v) / np.sqrt(len(v)))) if len(v) >= 5 else dict(shots=len(v))

    # ------------------------------------------------------------ everything as numbers
    def habits(self, seed=0):
        rng, S = np.random.default_rng(seed), self.shots()
        n = len(S)
        out = dict(name=self.name, possessions=len(self.p), shots=n, goals=sum(j["who"] == "goal" for _, _, j in S), enough=n >= ENOUGH)
        out["got_away"] = sum(p.shot for p in self.p) - sum(p.shot for p, _, _ in S)
        if n < 3:
            return out
        spot, goal = np.array([j["spot"] for _, _, j in S]), np.array([j["who"] == "goal" for _, _, j in S])
        out["spots"] = []
        for i in range(5):
            q = [j for _, _, j in S if j["spot"] == i]
            g = sum(j["who"] == "goal" for j in q)
            lo, hi = _range(g, len(q))
            out["spots"].append(dict(spot=i + 1, shots=len(q), goals=g, low=lo, high=hi, why={w: sum(j["why"] == w for j in q) for w in WHY}))
        out["stopped"] = {w: {v: sum(j["who"] == w and j["why"] == v for _, _, j in S) for v in WHY} for w in ("2-rod", "goalkeeper", "beside", "unclear")}

        # --- habits: what could the goalie learn about him?
        t = np.array([p.end for p, _, _ in S])
        u = np.array([float(np.interp(p.end, p.t, p.b)) for p, _, _ in S])
        out["when"] = dict(zip(("p10", "p25", "p50", "p75", "p90"), (round(float(v), 1) for v in np.percentile(t, [10, 25, 50, 75, 90]))))
        out["after_13"] = float((t > 13).mean())
        out["starts_at"] = [round(float(v), 3) for v in np.percentile(u, [25, 50, 75])]
        c = np.bincount(spot, minlength=5)
        sim = np.array([np.bincount(rng.integers(0, 5, n), minlength=5).max() for _ in range(2000)])
        out["favourite"] = dict(spot=int(c.argmax()) + 1, share=float(c.max() / n), chance=float(sim.mean() / n), sure=bool((sim >= c.max()).mean() < .03))
        near = np.array([S[i + 1][0].t0 - S[i][0].t0 < 400 for i in range(n - 1)])
        if near.sum() >= 5:
            same = lambda q: (q[:-1] == q[1:])[near].mean()
            null = np.array([same(rng.permutation(spot)) for _ in range(1000)])
            out["again"] = dict(same=float(same(spot)), chance=float(null.mean()), sure=bool(min((null >= same(spot)).mean(), (null <= same(spot)).mean()) < .02), pairs=int(near.sum()))
        q = np.array([min(.4, p.last - p.end) for p, _, _ in S])
        out["quick"] = dict(seconds=float(q.mean()), **points(q.mean(), q.std(ddof=1) / np.sqrt(n), *SCALE["quick"], -1))
        out["reading"], out["follow"], out["chances"] = self.reading(S), self.follow(S), self.chances(S)
        return out

    def rows(self):
        """One line per shot, for a table"""
        o = []
        for p, G, j in self.shots():
            e = self.expect(p, G)
            f = e[0] if e else None
            o.append(dict(seconds=round(p.t0 + p.last, 2), shooter=self.name, goalie=G.name if G else "", rod=p.rod, waited=round(p.end, 2), run_up=round(p.last - p.end, 2),
                          starts_at_mm=round(1000 * float(np.interp(p.end, p.t, p.b))), spot=j["spot"] + 1, goal=int(j["who"] == "goal"), stopped_by="" if j["who"] == "goal" else j["who"],
                          why="" if j["who"] == "goal" else j["why"], open_expected="" if f is None else round(float(f[j["spot"]]), 2), open_average="" if f is None else round(float(f.mean()), 2),
                          best_spot="" if f is None else int(f.argmax()) + 1, best_open="" if f is None else round(float(f.max()), 2)))
        return o


# ---------------------------------------------------------------------------------------------------- in words, and as a picture
_pc = lambda v: "%.0f%%" % (100 * v)


def tell(h):
    """The report about one shooter as text"""
    n = h["shots"]
    o = ["SHOOTER %s" % h["name"], "%d shots from the 3-rod in %d possessions, %d goals (%s). %d more balls got away and are not counted." % (
        n, h["possessions"], h["goals"], _pc(h["goals"] / max(n, 1)), max(0, h["got_away"]))]
    if n < 3:
        return "\n".join(o + ["Too little to say anything."])
    if not h["enough"]:
        o.append("Fewer than %d shots: take all of this as a first guess." % ENOUGH)
    o += ["", "Seen from the shooter. 1 = post nearest to him, 5 = far post.", "",
          "WHERE DO THE SHOTS GO, AND WHY DO THEY FAIL?   (range: with other shots it could have been this)",
          "  %-12s %5s  %-24s" % ("place", "shots", "goals") + "".join("%-9s" % v for v in ("already", "closed", "goalie", "beside", "cannot")),
          " " * 46 + "".join("%-9s" % v for v in ("closed", "too soon", "got there", "", "be told"))]
    for q in h["spots"]:
        g = "%4s (%s to %s)" % (_pc(q["goals"] / q["shots"]), _pc(q["low"]), _pc(q["high"])) if q["shots"] else ""
        o.append("  %-12s %5d  %-4d %-19s" % (NAMES[q["spot"] - 1], q["shots"], q["goals"], g) + "".join("%-9s" % (v or "-") for v in q["why"].values()))
    s = h["stopped"]
    o += ["", "  Stopped by the 2-rod %d, by the goalkeeper %d, beside the goal %d, cannot be told %d." % tuple(sum(s[k].values()) for k in ("2-rod", "goalkeeper", "beside", "unclear")),
          "  Already closed = the way was closed at the time to decide (%.1f s before the ball ran). Closed too soon = it closed" % SEE,
          "  before the hit: normal movement, bad moment. Goalie got there = open when the ball began to run, then closed.",
          "  One shot can be judged wrong. Look at the totals.", "", "DOES THE SHOOTER READ THE GOALIE?"]
    r = h["reading"]
    if "gain" not in r:
        o.append("  Too few shots at a goalie that is known well enough (%d)." % r["shots"])
    else:
        o += ["  Score %s" % in_points(r),
              "  The chosen places are open %+.0f points more often than shooting anywhere (%.0f were possible)." % (100 * r["gain"], 100 * r["possible"]),
              "     from knowing the weak places of this goalie %+.0f, from choosing the moment %+.0f" % (100 * r["weak_spots"], 100 * r["moment"]),
              "  Took the best of the five places %d of %d times (1 of 5 is luck)." % (r["best"], r["shots"])]
        if r["best"] and r["best"] < r["shots"]:
            o.append("     Goals then: %d of %d. At all other places: %d of %d." % (r["best_goals"], r["best"], r["other_goals"], r["shots"] - r["best"]))
        c = h["chances"]
        if "seconds" in c:
            o.append("  Good chances (a place that is open 3 of 4 times): %.1f of the %.1f s before a shot, taken in %d of %d shots." % (c["seconds"], c["of"], c["taken"], c["shots"]))
        if "early" in r:
            d = r["late"] - r["early"]
            o.append("  Learns the goalie: %+.0f points in the first half of the shots, %+.0f in the second%s." % (100 * r["early"], 100 * r["late"], "" if abs(d) > 2 * r["learns_se"] else " (no clear difference)"))
    f = h["follow"]
    if "gain" in f:
        o.append("  Follows the goalie: places that were more open than usual in the last three possessions: %+.0f points%s." % (100 * f["gain"], "" if abs(f["gain"]) > 2 * f["se"] else " (no more than chance)"))
    w, q, k = h["when"], h["quick"], h["favourite"]
    o += ["", "WHAT CAN A GOALIE LEARN FROM THIS?", "  Quick run-up: score %s, the ball runs %.2f s from start to hit." % (in_points(q), q["seconds"]),
          "  Shoots after %.1f s (half of the shots between %.1f and %.1f s, %s after 13 s)." % (w["p50"], w["p25"], w["p75"], _pc(h["after_13"])),
          "  Starts the run with the ball %+.0f mm from the centre (half between %+.0f and %+.0f)." % tuple(1000 * h["starts_at"][i] for i in (1, 0, 2)),
          "  Favourite place: %s, %s of the shots%s." % (NAMES[k["spot"] - 1], _pc(k["share"]), "" if k["sure"] else " (can be luck)")]
    if "again" in h:
        a = h["again"]
        o.append("  Same place twice in a row: %s (%s would be chance)%s." % (_pc(a["same"]), _pc(a["chance"]), "" if a["sure"] else ", no habit"))
    return "\n".join(o)


COLOURS = ((85, 138, 47), (120, 104, 92), (150, 134, 120), (78, 154, 211), (90, 80, 72), (62, 54, 48))     # goal, then WHY in this order (blue-green-red)


def sheet(h, w=900):
    """The same as a picture: a column for every place in the goal, goals below and the reasons of the others on top"""
    im = np.full((560, w, 3), (23, 17, 13), np.uint8)
    txt = lambda s, x, y, z=.45, c=(243, 237, 230), t=1: cv2.putText(im, s, (int(x), int(y)), 0, z, c, t, cv2.LINE_AA)
    grey = (170, 160, 150)
    txt("Shooter " + h["name"], 24, 38, .85, (78, 154, 211), 2)
    txt("%d shots, %d goals" % (h["shots"], h["goals"]), 24, 62, .45, grey)
    if "spots" not in h:
        return im
    x0, y0, cw, H = 24, 400, 96, 280
    top = max(q["shots"] for q in h["spots"]) or 1
    for i, q in enumerate(h["spots"]):
        x, y = x0 + i * cw, y0
        for n, c in zip([q["goals"]] + list(q["why"].values()), COLOURS):
            if n:
                d = H * n / top
                cv2.rectangle(im, (x + 6, int(y - d) + 2), (x + cw - 18, int(y)), c, -1)
                if d > 11:
                    txt(str(n), x + 36, y - d / 2 + 5, .42 if d > 16 else .36)
                y -= d
        txt(NAMES[i], x + 6, y0 + 20, .4)
        txt(_pc(q["goals"] / q["shots"]) if q["shots"] else "-", x + 22, y0 + 46, .65, (140, 200, 110), 2)
    txt("goals", x0 + 6, y0 + 64, .38, grey)
    x = x0 + 5 * cw + 14
    for i, (n, c) in enumerate(zip(("Goal",) + SAID, COLOURS)):
        cv2.rectangle(im, (x, 92 + i * 24), (x + 14, 106 + i * 24), c, -1)
        txt(n, x + 22, 104 + i * 24)
    y = 262
    r, q = h["reading"], h["quick"]
    for n, v in (("Reads the goalie", r), ("Quick run-up", q)):
        txt(n, x, y)
        if v.get("score") is None:
            txt("too few shots", x + 170, y, .45, grey)
        else:
            cv2.rectangle(im, (x, y + 8), (x + 300, y + 18), (45, 38, 32), -1)
            cv2.rectangle(im, (x + 3 * v["low"], y + 8), (x + 3 * v["high"], y + 18), (95, 84, 74), -1)
            cv2.rectangle(im, (x + 3 * v["score"] - 2, y + 5), (x + 3 * v["score"] + 2, y + 21), (78, 154, 211), -1)
            txt(str(v["score"]), x + 170, y, .55, (243, 237, 230), 2)
        y += 48
    c = h["chances"]
    if "seconds" in c:
        txt("Good chances: %.1f of %.1f s," % (c["seconds"], c["of"]), x, y + 6)
        txt("taken in %d of %d shots" % (c["taken"], c["shots"]), x, y + 26)
    a = h["when"]
    txt("Shoots after %.1f s, half between %.1f and %.1f s" % (a["p50"], a["p25"], a["p75"]), x, y + 56)
    k = h["favourite"]
    txt("Favourite: %s%s" % (NAMES[k["spot"] - 1], "" if k["sure"] else " (can be luck)"), x, y + 76)
    txt("1 = post nearest to the shooter. One shot can be judged wrong: look at the totals.", 24, 530, .42, grey)
    return im
