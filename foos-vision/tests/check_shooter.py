"""Does the shooter analysis still say the same? Uses measured possessions (not pictures) of two shooters and their goalies.

  python tests/check_shooter.py          the numbers
  python tests/check_shooter.py report   the whole report of both shooters
"""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from foos.goalie import Goalie, load, save
from foos.shooter import Shooter, results, tell

# name: (shots, goals, stopped by the 2-rod, by the goalkeeper, favourite spot that is more than luck)
EXPECTED = {"2015 right": (34, 16, 4, 7, None), "December 2026, white shirt": (43, 23, 9, 11, None)}


def players(rows):
    G, S = {}, {}
    for p, g, s in rows:
        G.setdefault(g, Goalie(g)).add(p)
        if s:
            S.setdefault(s, Shooter(s)).add(p, G[g])
    return G, S


def main():
    bad, rows = 0, load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "shooters.npz"))
    _, S = players(rows)
    for name, m in S.items():
        h = m.habits()
        if "report" in sys.argv:
            print(tell(h) + "\n\n" + "=" * 100 + "\n")
        got = h["shots"], h["goals"], *(sum(h["stopped"][k].values()) for k in ("2-rod", "goalkeeper")), h["favourite"]["spot"] if h["favourite"]["sure"] else None
        ok = got == EXPECTED.get(name) and sum(q["shots"] for q in h["spots"]) == h["shots"] == len(m.rows()) and 0 <= h["reading"]["score"] <= 100
        bad += not ok
        print("%-28s %s  %d shots, %d goals, stopped by the 2-rod %d and the goalkeeper %d, favourite %s, reads the goalie %d (%d to %d)" % (
            name, "ok " if ok else "BAD", *got, h["reading"]["score"], h["reading"]["low"], h["reading"]["high"]))
    # kept and read again: nothing may change
    f = os.path.join(tempfile.mkdtemp(), "x.npz")
    save(f, rows)
    again = {n: m.habits() for n, m in players(load(f))[1].items()}
    same = all(again[n]["stopped"] == m.habits()["stopped"] for n, m in S.items())
    # goals come from the events of the game
    P = [p for p, _, _ in rows if p.goal]
    log = [dict(kind="GOAL", rod=p.rod, t=p.t0 + p.last + .3, own_goal=False, entry_cm=3.0) for p in P[:5]]
    for p in P[:6]:
        p.goal = None
    results(P[:6], log)
    marked = [p.goal for p in P[:6]] == [True] * 5 + [False]
    bad += (not same) + (not marked)
    print("saved and read again: %s, goals taken from the events: %s" % ("ok" if same else "BAD", "ok" if marked else "BAD"))
    print("%d wrong" % bad)
    return bad


if __name__ == "__main__":
    sys.exit(main() > 0)
