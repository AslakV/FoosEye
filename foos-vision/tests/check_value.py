"""Is the worth of the ball worked out right, and do the points add up?

  python tests/check_value.py
"""
import csv, os, sys
import numpy as np
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
import json
from foos import value as V

bad = []


def check(name, ok, more=""):
    print("  %-66s %s %s" % (name, "ok" if ok else "BAD", more))
    if not ok:
        bad.append(name)


def games():
    """The balls that were counted: 57 games"""
    G = {}
    with open(os.path.join(ROOT, "analysis", "balls.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            G.setdefault(r["game"], []).append(dict(team=r["team"], unit=V.UNITS.index(r["rod"]), players=r["players"], to=None if r["went_to"] == "stopped" else V.TO.index(r["went_to"])))
    return list(G.values())


def play(P, rng, n):
    """Lets the ball run by dice, n times from each unit: +1 if the team that had it makes the next goal, else -1"""
    out = []
    for u in range(3):
        s = 0
        for _ in range(n):
            k, sign = u, 1
            while True:
                c = rng.choice(8, p=P[k])
                if c >= 6:
                    s += sign if c == V.GOAL else -sign
                    break
                k, sign = c % 3, sign if c < 3 else -sign
        out.append(s / n)
    return np.array(out)


class Game:
    names = ["goalkeeper", "2-rod", "3-rod", "5-rod", "5-rod", "3-rod", "2-rod", "goalkeeper"]
    side, team = list("LLRLRLRR"), dict(L="blue", R="red")


def main():
    G = games()
    d = json.load(open(V.FILE, encoding="utf-8"))
    for k in ("doubles", "singles"):
        T = V.count([q for g in G for q in g if q["players"] == k])
        check("%s: the table is what was counted" % k, np.array_equal(T, d[k]["counts"]), "%d balls" % T.sum())
    m = V.model()
    P = m.T / m.T.sum(1, keepdims=True)
    s = play(P, np.random.default_rng(0), 6000)
    check("the solved values are what dice give", np.abs(s - m.v).max() < .035, "%s and %s" % (m.v.round(2), s.round(2)))
    p = V.next_goal(m.T)
    check("chance for - chance against = worth", np.allclose(2 * p[:3] - 1, m.v) and np.allclose(p[:3] + p[3:], 1))
    # the simple way, without any model: who made the next goal?
    Y = [[], [], []]
    for g in G:
        nxt = None
        for q in reversed([q for q in g if q["players"] == "doubles"]):
            if q["to"] in (V.GOAL, V.AGAINST):
                nxt = q["team"] if q["to"] == V.GOAL else "blue" if q["team"] == "red" else "red"
            if nxt:
                Y[q["unit"]].append(1 if nxt == q["team"] else -1)
    for u in range(3):
        a, e = np.mean(Y[u]), 1.96 * np.std(Y[u]) / len(Y[u]) ** .5
        check("%s: next goals simply counted agree" % V.UNITS[u], abs(a - m.v[u]) < e, "%+.2f, counted %+.2f +- %.2f" % (m.v[u], a, e))
    E = V.rate([q for g in G for q in g if q["players"] == "doubles"])
    R = E["red"] + E["blue"]
    check("the points of all rods together are 0", abs(sum(r["points"] for r in R)) < .1)
    check("the average rod has 0 with the ball and at stopping", all(abs(sum(r[k] for r in R if r["unit"] == u)) < .1 for u in V.UNITS for k in ("with_ball", "without_ball")))
    A, B, z = [], [], []
    for g in G:
        r = V.rate(g)
        A.append(sum(q["points"] for q in r["red"]))
        B.append(sum((1 if (q["to"] == V.GOAL) == (q["team"] == "red") else -1) for q in g if q["to"] in (V.GOAL, V.AGAINST)))
        z += [q["points"] / q["luck"] for w in r.values() for q in w if q["balls"] + q["faced"] >= 8]
    check("the points of a team follow the result", np.corrcoef(A, B)[0, 1] > .98, "r = %.3f" % np.corrcoef(A, B)[0, 1])
    check("the luck number is about right", .95 < np.std(z) < 1.3, "%.2f, only luck would be 1" % np.std(z))
    # one made up game. Blue: 5-rod to 3-rod, goal. The ball is carried back over the table. Red kicks off, loses it, blue's 2-rod has it
    H = [dict(rod=r, t0=a, t1=b, four=.9) for r, a, b in ((3, 0, 4), (5, 4.4, 9), (5, 11, 11.4), (4, 14, 18), (1, 18.5, 21), (0, 21.2, 22), (1, 22.1, 25), (4, 25.5, 26))]
    L = [dict(kind="GOAL", t=9.1, team="blue", rod=5), dict(kind="kick-off", t=13.5, put=13.0, played=14.0, rod=4), dict(kind="GOAL", t=27.0, team="red", rod=2)]
    Q = V.balls(H, L, Game, [(-1, 30)])
    got = [(q["team"], V.UNITS[q["unit"]], q["to"] is not None and V.TO[q["to"]]) for q in Q]
    want = [("blue", "5-rod", "own 3-rod"), ("blue", "3-rod", "goal"), ("red", "5-rod", "other defence"), ("blue", "defence", "other 5-rod"), ("red", "5-rod", "own 3-rod"), ("red", "3-rod", "goal")]
    check("a made up game is followed ball by ball", got == want, "" if got == want else str(got))
    check("saved and read again it is the same", [(q["unit"], q["to"]) for q in V.back(V.words(Q))] == [(q["unit"], q["to"]) for q in Q])
    check("doubles and singles are told apart", V.players(H) == "doubles" and V.players([dict(h, four=0) for h in H]) == "singles")
    print("%d wrong" % len(bad))


if __name__ == "__main__":
    main()
    sys.exit(len(bad) > 0)
