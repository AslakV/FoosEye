"""What is the ball worth, and which rod earns the points?

The value of a rod having the ball = chance that its team makes the next goal - chance that the other team does.
  +1 a goal for sure,  0 even,  -1 a goal for the other team for sure.

A rod does three things with a ball: it scores, a team mate gets it, or the other team gets it. How often each happens is
counted in real games (rod_values.json). What a team mate or an opponent can do with the ball is again the value of that rod,
so all values depend on each other. They are three equations with three unknowns:

  value = goals - goals against + sum(share to a team mate x his value) - sum(share to an opponent x his value)

Both teams get the same numbers, but doubles and singles have their own: alone nobody can hold all four rods. A game is doubles
if one team often holds four rods at the same time. The 2-rod and the goalkeeper are one unit, the defence: the ball goes to and fro between them.

With these values every ball a rod had can be judged by what became of it (see rate).
"""
import json, os
import numpy as np

UNITS = ("defence", "5-rod", "3-rod")
SHOWN = ("2-rod + goalkeeper", "5-rod", "3-rod")
UNIT = {"goalkeeper": 0, "2-rod": 0, "5-rod": 1, "3-rod": 2}
TO = ("own defence", "own 5-rod", "own 3-rod", "other defence", "other 5-rod", "other 3-rod", "goal", "goal against")
GOAL, AGAINST = 6, 7                                         # columns: own units 0-2, units of the other team 3-5, goal, goal against
LINES = ((2, 1, 0), (1, 0), (0,))                            # units of the other team that a ball from this unit has to pass on its way to the goal
FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rod_values.json")


def players(holds, a=-1e9, b=1e9):
    """Doubles or singles?"""
    H = [(h["t1"] - h["t0"], h["four"]) for h in holds if a - .1 <= h["t0"] <= b and "four" in h]
    s = sum(d for d, _ in H)
    return "singles" if s > 10 and sum(d * f for d, f in H) < .2 * s else "doubles"


def balls(holds, log, game, spans):
    """Every ball that a unit had: from the moment it got it until somebody else had it, or a goal.
    -> list of dict(team, unit, rod, t0, t1, to = column 0-7, or None if play was stopped, players = "doubles" or "singles")"""
    unit, team = [UNIT[n] for n in game.names], [game.team[s] for s in game.side]
    other = {a: b for a, b in (("red", "blue"), ("blue", "red"))}
    out = []
    for a, b in spans:
        goals = sorted((e for e in log if e["kind"] == "GOAL" and e.get("counted") is not False and a - .1 <= e["t"] <= b + .1), key=lambda e: e["t"])
        serves = [e for e in log if e["kind"] == "kick-off" and a - 60 <= e["t"] <= b + .1]
        H, kind = [h for h in holds if a - .1 <= h["t0"] <= b], players(holds, a, b)
        for i, g in enumerate(goals):                        # after a goal the ball is only carried and put down, until the kick-off
            end = goals[i + 1]["t"] if i + 1 < len(goals) else g["t"] + 60
            k = [e.get("put", e["t"]) for e in serves if g["t"] < e.get("put", e["t"]) and e["t"] < end + .1]
            first = [h["t0"] for h in H if g["t"] < h["t0"] <= min(end, g["t"] + 25) and unit[h["rod"]] == 1 and team[h["rod"]] != g["team"]]
            begin = k[0] - .3 if k else first[0] if first else g["t"]
            H = [h for h in H if not (g["t"] + .05 < h["t0"] < begin and h["t1"] <= begin + .6)]
        cur = None

        def close(to):
            nonlocal cur
            if cur:
                out.append(dict(cur, to=to, players=kind))
            cur = None
        for t, is_goal, q in sorted([(h["t0"], 0, h) for h in H] + [(e["t"], 1, e) for e in goals], key=lambda x: x[:2]):
            r = q["rod"]
            if is_goal:
                if r is not None and team[r] == q["team"] and not q.get("own_goal") and not (cur and cur["team"] == team[r] and cur["unit"] == unit[r]):
                    # scored by a rod that never held the ball: it took it and shot at once
                    close(None if cur is None else unit[r] + (0 if cur["team"] == team[r] else 3))
                    cur = dict(team=team[r], unit=unit[r], rod=r, t0=t, t1=t)
                if cur:
                    cur["t1"] = min(cur["t1"], t)
                    close(GOAL if cur["team"] == q["team"] else AGAINST)
                continue
            u, tm = unit[r], team[r]
            stopped = cur and (t - cur["t1"] > 15 or any(cur["t1"] < e["t"] <= t + .5 for e in serves))
            if cur and not stopped and (cur["team"], cur["unit"]) == (tm, u):
                cur["t1"] = q["t1"]
                continue
            close(None if stopped or cur is None else u + (0 if cur["team"] == tm else 3))
            cur = dict(team=tm, unit=u, rod=r, t0=t, t1=q["t1"])
        close(None)
    return [q for q in out if q["team"] in other]


def count(B):
    """3 x 8 table: how often did a ball from each unit go where?"""
    T = np.zeros((3, 8))
    for q in B:
        if q["to"] is not None:
            T[q["unit"], q["to"]] += 1
    return T


def solve(T):
    """The three values from the table of counts"""
    P = np.asarray(T, float)
    P = P / P.sum(1, keepdims=True)
    return np.linalg.solve(np.eye(3) - P[:, :3] + P[:, 3:6], P[:, GOAL] - P[:, AGAINST])


def passed(u, to):
    """How many units of the other team did this ball get past?"""
    L = LINES[u]
    if to == GOAL:
        return len(L)
    if to < 3:                                               # a team mate further ahead has it; behind = it was thrown back at the first one
        return {(0, 1): 1, (0, 2): 2, (1, 2): 1}.get((u, to), 0)
    return L.index(to - 3) if 3 <= to < 6 and to - 3 in L else 0


class Values:
    def __init__(self, T):
        self.T = np.asarray(T, float)
        self.v = solve(self.T)
        self.worth = np.r_[self.v, -self.v, 1, -1]           # of each column, for the team that had the ball
        self.spread = np.array([np.sqrt(np.average((self.worth - self.v[u]) ** 2, weights=self.T[u])) for u in range(3)])
        # what a ball is worth on average once it has got past the first, second ... unit of the other team
        self.after = [[self._mean(u, n) for n in range(len(LINES[u]) + 1)] for u in range(3)]

    def _mean(self, u, n):
        w = np.array([self.T[u, c] * (passed(u, c) >= n) for c in range(8)])
        return float(w @ self.worth / w.sum()) if w.sum() else 0.0

    def ball(self, q):
        """Points of one ball -> (for the unit that had it, [(unit of the other team, points), ...]). They add up to 0."""
        u, w, A = q["unit"], float(self.worth[q["to"]]), self.after[q["unit"]]
        n, D = passed(u, q["to"]), []
        for i in range(n):                                   # it got past this one: worse than average
            D.append((LINES[u][i], A[i] - (A[i + 1] if i + 1 < len(LINES[u]) else w)))
        if n < len(LINES[u]):                                # and this one stopped it
            D.append((LINES[u][n], A[n] - w))
        return w - float(self.v[u]), D


_models = {}
MIX = 100                                                    # so few singles were counted that this many balls of doubles are mixed in for each rod


def model(kind="doubles"):
    if not _models:
        with open(FILE, encoding="utf-8") as f:
            d = json.load(f)
        two, one = (np.array(d[k]["counts"], float) for k in ("doubles", "singles"))
        _models.update(doubles=Values(two), singles=Values(one + MIX * two / two.sum(1, keepdims=True)))
    return _models[kind]


def rate(B):
    """-> {team: [one dict per unit]}. with_ball, without_ball and points are goals more or less than an average rod with the same balls."""
    kind = B[-1]["players"] if B else "doubles"
    out = {k: [dict(unit=UNITS[u], name=SHOWN[u], players=kind, balls=0, goals=0, made=0.0, normal=0.0, with_ball=0.0, faced=0, without_ball=0.0, var=0.0)
               for u in range(3)] for k in ("red", "blue")}
    for q in B:
        if q["to"] is None:
            continue
        m = model(q["players"])
        a, D = m.ball(q)
        r, foe = out[q["team"]][q["unit"]], out["blue" if q["team"] == "red" else "red"]
        r["balls"] += 1
        r["goals"] += q["to"] == GOAL
        r["made"] += float(m.worth[q["to"]])
        r["normal"] += float(m.v[q["unit"]])
        r["with_ball"] += a
        r["var"] += m.spread[q["unit"]] ** 2
        for k, p in D:
            foe[k]["without_ball"] += p
            foe[k]["var"] += p * p
            foe[k]["faced"] += 1
    for R in out.values():
        for r in R:
            r["made"] = round(r["made"] / r["balls"], 3) if r["balls"] else None
            r["normal"] = round(r["normal"] / r["balls"] if r["balls"] else float(model(kind).v[UNITS.index(r["unit"])]), 3)
            r["points"] = round(r["with_ball"] + r["without_ball"], 3)
            r["luck"] = round(float(np.sqrt(r.pop("var"))), 3)     # two of three average rods end up within +- this
            r["with_ball"], r["without_ball"] = round(r["with_ball"], 3), round(r["without_ball"], 3)
    return out


def words(B):
    """The balls in a form to save: what became of each one, in words"""
    return [dict(rod=q["rod"], team=q["team"], t0=round(q["t0"], 2), t1=round(q["t1"], 2), to=None if q["to"] is None else TO[q["to"]], players=q["players"]) for q in B]


def back(L):
    """The other way round, for saved games"""
    return [dict(rod=q["rod"], team=q["team"], unit=(0, 0, 2, 1, 1, 2, 0, 0)[q["rod"]], t0=q["t0"], t1=q["t1"], to=None if q["to"] is None else TO.index(q["to"]), players=q.get("players", "doubles")) for q in L]


def next_goal(A, B=None):
    """Chance that team A makes the next goal: when A has the ball on each unit, then when B has it. A, B: tables of counts"""
    P, Q = [np.asarray(T, float) / np.sum(T, 1, keepdims=True) for T in (A, A if B is None else B)]
    M = np.block([[P[:, :3], P[:, 3:6]], [Q[:, 3:6], Q[:, :3]]])
    return np.linalg.solve(np.eye(6) - M, np.r_[P[:, GOAL], Q[:, AGAINST]])


def game(A, B=None, to=5):
    """-> share of the goals that A makes, chance that A wins a game to 5. After a goal the other team has the ball on its 5-rod."""
    p = next_goal(A, B)
    a, b = p[1], p[4]                                        # A kicks off, B kicks off
    F = np.zeros((to + 1, to + 1, 2))                        # chance to win from this score, by who kicks off
    F[to, :to] = 1
    for i in range(to - 1, -1, -1):
        for j in range(to - 1, -1, -1):
            for k, q in enumerate((a, b)):
                F[i, j, k] = q * F[i + 1, j, 1] + (1 - q) * F[i, j + 1, 0]
    return share(a, b), float(F[0, 0].mean())


def share(a, b):
    """Long run share of the goals: after an own goal B kicks off, after a goal against A does"""
    return float(a / (1 + a - b))


def better(T, u, to, by=.1):
    """The table if "by" more of all balls from this unit went to one of the columns "to", and fewer everywhere else"""
    P = np.asarray(T, float) / np.sum(T, 1, keepdims=True)
    good = np.isin(np.arange(8), to)
    s = P[u][good].sum()
    P[u][good] *= (s + by) / s
    P[u][~good] *= (1 - s - by) / (1 - s)
    return P


def signed(v, n=2):
    return "-" if v is None else "%+.*f" % (n, v + 0)


def text(E):
    """The table for the report. E: from rate()"""
    if sum(r["balls"] for R in E.values() for r in R) < 20:
        return []
    L = ["", "WHAT THE RODS EARNED (in goals: how much better than an average rod with the same balls. +- is how much luck alone usually does)",
         "%-5s %-20s %6s %6s %15s %9s %15s %10s %12s" % ("team", "rod", "balls", "goals", "worth per ball", "average", "with the ball", "stopping", "together")]
    for tm in ("red", "blue"):
        for r in E[tm]:
            L.append("%-5s %-20s %6d %6d %15s %9s %15s %10s %7s +-%4.2f%s" % (tm, r["name"], r["balls"], r["goals"], signed(r["made"], 3), signed(r["normal"], 3),
                                                                         signed(r["with_ball"]), signed(r["without_ball"]), signed(r["points"]), r["luck"], " *" if clear(r) else ""))
    return L + ["Compared with average %s.   Worth per ball: 0 = even, 1 = a goal for the own team, -1 = a goal for the other team.   * = probably more than luck" % E["red"][0]["players"]]


def clear(r):
    """More than luck does in 9 of 10 cases? Not said about a handful of balls"""
    return r["balls"] + r["faced"] >= 25 and abs(r["points"]) > 1.65 * r["luck"] and abs(r["points"]) >= 1
