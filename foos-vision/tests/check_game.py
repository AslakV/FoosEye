"""Are goals and shots understood from the places of ball and rods? Pieces of two doubles matches of 2026, measured from the video.

  python tests/check_game.py
"""
import json, os, sys, types
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from foos.game import Game
from foos.scout import Scout
from foos.session import Session

F = np.load(os.path.join(HERE, "moments.npz"))
bad = 0


def play(name, every=1):
    """Everything after the tracker, without the close looks at the pictures. every: 2 = as if every second picture had been skipped"""
    se, team, near = Session(), json.loads(str(F[name + "_team"])), float(F[name + "_near"])
    se.tr = types.SimpleNamespace(team=team, rods=[types.SimpleNamespace(foot=np.zeros(r["figures"])) for r in se.prof["rods"]])
    se.game, se._details = Game(se.prof, team, near), lambda new, t: new
    se.scout = Scout(se.prof, se.game.ys, team)
    n = lambda v: None if np.isnan(v) else float(v)
    for i in range(0, len(F[name + "_t"]), every):
        t, b, c, h = float(F[name + "_t"][i]), F[name + "_ball"][i], F[name + "_beads"][i], F[name + "_reach"][i]
        rods = [dict(rod=k, slide=n(q[0]), angle=n(q[1]), turn=float(q[2]), hand=q[3] > 0, slide_conf=n(q[4])) for k, q in enumerate(F[name + "_rods"][i])]
        s = dict(t=t, rods=rods, reach_in=None if np.isnan(h[0]) else dict(x=float(h[0]), y=float(h[1]), area=float(h[2])),
                 ball=dict(seen=b[0] > 0, x=n(b[1]), y=n(b[2]), vx=n(b[3]), vy=n(b[4]), speed=n(b[5]), in_goal=b[6] > 0, others=int(b[7]), missing=float(b[8])))
        se.understand(s, t, json.loads(str(c)) if c else None)
        se.line.add(s, se.game.pos)
        se.last = s
    return se


def check(name, ok, more=""):
    global bad
    print("  %-78s %s  %s" % (name, "ok" if ok else "BAD", more))
    bad += not ok


se = play("back")
S = [e for e in se.log if e["kind"] == "shot"]
check("a shot that comes straight back to the shooter is a shot, saved by the 2-rod", [(e["rod"], e["result"], e["by"], round(e["t"])) for e in S][:1] == [(2, "saved", 1, 129)], [(e["t"], e["rod"], e["result"]) for e in S])
se = play("far")
G = [e for e in se.log if e["kind"] == "GOAL"]
check("a goal from the 2-rod across the whole table, seen in only one picture on its way", any(e["rod"] == 1 and abs(e["t"] - 332.5) < .2 and e["team"] == "blue" for e in G), [(e["t"], e["rod"]) for e in G])
P = se.pauses(320, 371)
check("the time-out after it is a pause", len(P) == 1 and P[0][2] == "goal" and abs(P[0][0] - 332.5) < .2 and abs(P[0][1] - 367.9) < .5, P)
se = play("first")
G = [e for e in se.log if e["kind"] == "GOAL"]
check("a goal from the other 2-rod", [(e["rod"], round(e["t"])) for e in G] == [(6, 45)], [(e["t"], e["rod"]) for e in G])
se = play("roll")
G = [e for e in se.log if e["kind"] == "GOAL"]
check("a slow ball that is shot the other way: the goal is not given to the wrong team", [(e["team"], e["rod"], round(e["t"])) for e in G] == [("red", 6, 740)], [(e["t"], e["team"], e["rod"]) for e in G])
print("%d wrong" % bad)
