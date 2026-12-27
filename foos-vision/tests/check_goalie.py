"""Does the goalie analysis still find the same habits? Uses measured possessions (not pictures) of four goalies.

  python tests/check_goalie.py          the numbers
  python tests/check_goalie.py report   the whole report of every goalie
"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from foos.goalie import Goalie, Possession, NAMES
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
    print("%d wrong" % bad)
    return bad


if __name__ == "__main__":
    sys.exit(main() > 0)
