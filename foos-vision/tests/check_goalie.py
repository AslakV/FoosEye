"""Does the goalie analysis still find the same habits? Uses measured possessions (not pictures) of four goalies.

  python tests/check_goalie.py          the numbers
  python tests/check_goalie.py report   the whole report of every goalie
"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from foos.goalie import DIAGONAL, Goalie, Possession, NAMES, SPOTS, arrives_open, outlook, picture, room
from foos.scout import tell

# name: (weakest spot, does the goalie race?, spots that are a trap)
EXPECTED = {"2015 right": (5, True, [5]), "2019 left": (1, False, []), "April 2026 right, from 1:24": (5, True, [4, 5]), "December 2026 left, green print": (5, False, [])}


def load():
    z = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "goalies.npz"), allow_pickle=False)
    out = {}
    for i, name in enumerate(z["names"]):
        G = out[str(name)] = Goalie(str(name))
        a = 0
        for who, rod, n, t0, first, end, hit, shot in z["head"]:
            v = z["data"][a:a + int(n)] / 1e4
            a += int(n)
            if who == i:
                G.add(Possession(int(rod), t0, first + np.arange(int(n)) / 30, v[:, 0], v[:, 1:3], v[:, 3], shot=bool(shot), end=end, hit=hit))
    return out


def main():
    bad = 0
    for name, G in load().items():
        h = G.habits()
        if "report" in sys.argv:
            print(tell(h) + "\n\n" + "=" * 100 + "\n")
        t, r = h["test"], h["race"]
        weak = max(h["open"], key=lambda q: q["share"])["spot"]
        got = (weak, max(r.get("z", [0])) > 3, [q["spot"] for q in h["trap"]])
        ok = got == EXPECTED[name] and t["habits_best_moments"] > t["any_spot"] + .2
        bad += not ok
        print("%-34s %s  weakest %-11s race %-5s trap %-4s open goal: anywhere %.0f%%, widest hole %.0f%%, habits %.0f%%, best moments %.0f%%" % (
            name, "ok " if ok else "BAD", NAMES[weak - 1], got[1], got[2] or "-", *(100 * t[k] for k in ("any_spot", "widest_hole", "habits", "habits_best_moments"))))
    # diagonal shots: a man on the way closes it, one beside it does not. Straight and diagonal are forecast from the same moments
    w, far = DIAGONAL, 9.0
    at = lambda g, m: list(room(np.array([g]), np.array([m]), w)[0] > 0)
    ok = w.hit[0] > .05 and abs(w.goal).max() < .01 and at(far, (-far, far)) == [True, True] and at(w.one[1] - .02, (-far, far)) == [True, False] and at(far, (w.two[0], far)) == [False, True] and np.allclose(w.goal, -w.goal[::-1]) and np.allclose(w.angle, -w.angle[::-1])
    G = load()["2019 left"]
    f, d = (G.forecast(picture(G.p[0])[20:50], **k) for k in ({}, dict(ways=w)))
    ok = ok and f.shape == (30, len(SPOTS)) and d.shape == (30, 2) and 0 <= d.min() <= d.max() <= 1
    bad += not ok
    print("diagonal shots: %s" % ("ok" if ok else "BAD"))
    # how open is it now: something to say about a goalie who was never seen (these four are also in usual.npz, so this one looks too good here)
    err = np.zeros(3)
    for q in load().values():
        known, new = Goalie(), Goalie()
        for p in q.p[:20]:
            known.add(p)
        for p in q.p[20:32]:
            i = np.where((p.t > .3) & (p.t < p.end))[0][::5]
            y = arrives_open(p)[i]
            i, y = i[np.isfinite(y).all(1)], y[np.isfinite(y).all(1)]
            if len(i):
                err += [((f - y) ** 2).mean() for f in (outlook(new, picture(p)[i]), outlook(known, picture(p)[i]), np.full(y.shape, .5))]
    ok = max(err[:2]) < .9 * err[2] and outlook(Goalie(), np.zeros(5), DIAGONAL).shape == (1, 2)
    bad += not ok
    print("how open is it now: %s  error for a new goalie %.2f, after 20 possessions %.2f of a guess" % ("ok " if ok else "BAD", err[0] / err[2], err[1] / err[2]))
    print("%d wrong" % bad)
    return bad


if __name__ == "__main__":
    sys.exit(main() > 0)
