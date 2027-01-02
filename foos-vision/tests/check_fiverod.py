"""Does the 5-rod analysis still say the same? Uses measured holds (not pictures) of players from two matches.

  python tests/check_fiverod.py          the numbers
  python tests/check_fiverod.py report   the whole report of every player
"""
import os, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from foos.fivewords import sheet_blocker, sheet_passer, tell_blocker, tell_passer
from foos.fiverod import AT, FIGS, Blocker, Hold, Holds, judge, load, open_ways, outlook, picture, save
from foos.passer import Passer

HERE = os.path.dirname(os.path.abspath(__file__))
# defender: (holds, passes, stopped, way that is open most); passer: (passes, caught, stopped by the 5-rod, shots, goals)
DEFENCE = {"April 2026, black and white print": (71, 51, 22, "wall"), "Dec 2026, jeans shirt": (51, 41, 14, "lane")}
OFFENCE = {"April 2026, black and white print": (47, 24, 16, 9, 2), "Dec 2026, jeans shirt": (50, 21, 18, 7, 1)}


def players(rows):
    B, P = {}, {}
    for h, b, s in rows:
        B.setdefault(b, Blocker(b)).add(h)
    for h, b, s in rows:
        P.setdefault(s, Passer(s)).add(h, B[b])
    return B, P


def game(x_hit, slide, hz=60, back=False):
    """A made up hold: the ball lies 20 cm to the left of the middle, runs to x_hit and is played straight ahead at 1 s"""
    ys = [(3.5 - i) * .165 for i in range(8)]
    rods = lambda: [dict(feet=[slide + f for f in (FIGS if i in (3, 4) else (np.arange(3) - 1) * .199 if i in (2, 5) else [0.0])], hand=True, known=True, turn=0) for i in range(8)]
    for i in range(int(2 * hz)):
        t = i / hz
        x = np.interp(t, (0, .7, 1), (-.20, -.20, x_hit))
        f = np.interp(t, (0, 1, 1.35), (0, 0, .7)) if t < 1.35 else .7
        if back and f > .14:
            f = max(-.3, .28 - f)
        yield dict(t=t, ball=dict(seen=True, x=x, y=ys[3] - f), rods=rods())


def main():
    bad, rows = 0, load(os.path.join(HERE, "holds.npz"))

    def check(name, ok, more=""):
        nonlocal bad
        bad += not ok
        print("%-62s %s  %s" % (name, "ok " if ok else "BAD", more))
    B, P = players(rows)
    for name, want in DEFENCE.items():
        h = B[name].habits()
        if "report" in sys.argv:
            print(tell_blocker(h) + "\n\n" + "=" * 100 + "\n")
        weak = max(h["open"], key=lambda q: q["share"])["way"]
        got = len(B[name].p), h["stopped"]["passes"], h["stopped"]["stopped"], weak
        t = h["test"]
        check("defence, " + name, got == want and abs(sum(q["share"] for q in h["stands"]) - 1) < 1e-6 and t["habits"] > t["any_spot"] + .1 and 0 <= h["scores"]["cover"]["score"] <= 100 and sheet_blocker(h).std() > 5,
              "%d holds, %d passes, %d stopped, most open: %s. Open: any way %.0f%%, knowing the habits %.0f%%" % (*got, 100 * t["any_spot"], 100 * t["habits"]))
    for name, want in OFFENCE.items():
        h = P[name].habits()
        if "report" in sys.argv:
            print(tell_passer(h) + "\n\n" + "=" * 100 + "\n")
        e = {q["end"]: q["times"] for q in h["ends"]}
        got = h["passes"], e["caught"], e["5-rod"], h["shots"]["shots"], h["shots"]["goals"]
        check("offence, " + name, got == want and sum(e.values()) == h["passes"] == sum(q["passes"] for q in h["ways"]) and len(P[name].rows()) == h["passes"] + h["shots"]["shots"] and sheet_passer(h).std() > 5,
              "%d passes, %d caught, %d stopped, %d shots, %d goals" % got)
    # kept and read again: nothing may change
    f = os.path.join(tempfile.mkdtemp(), "x.npz")
    save(f, rows)
    again = load(f)
    same = all(a[1:] == b[1:] and a[0].goal == b[0].goal and a[0].log == b[0].log and judge(a[0]) == judge(b[0]) for a, b in zip(rows, again))
    check("saved and read again", len(rows) == len(again) and same)
    # one man can never close the wall and the lane at once, and somewhere there is always a way
    o = open_ways(np.linspace(-.0725, .0725, 300)) > 0
    check("wall and lane are never closed together", (o[:, 0] | o[:, 1]).all() and not o[:, 0].all() and not o[:, 1].all() and not o[:, 2].all())
    # a made up pass, picture by picture: past the 5-rod at the wall, and stopped by it
    out = []
    for x, slide, back in ((-.31, .03, False), (-.31, -.06, True), (-.24, .03, False)):
        H, got = Holds(dict(ball_diameter=.0345, foot_length=.092, rod_height=.0952, rods=[dict(figures=1, pitch=.1)] * 8), [(3.5 - i) * .165 for i in range(8)]), []
        for s in game(x, slide, back=back):
            got.append(H.step(s))
        p = next((q for q in got if q is not None), None)
        p.log = None if back else dict(kind="pass", by=None)
        j = judge(p)
        out.append((j["way"], j["end"], j["why"], round(j["x"], 2), round(j["time"], 1), round(j["run"], 1)))
    check("a pass is understood", [q[:3] for q in out] == [(0, "caught", ""), (0, "5-rod", "already closed"), (1, "caught", "")] and all(abs(q[4] - 1) <= .1 and .1 < q[5] < .5 for q in out), str(out))
    # how open is it now: something to say about a player who was never seen (these are also in usual5.npz, so it looks a little too good here)
    err = np.zeros(3)
    for q in B.values():
        known, new = Blocker(), Blocker()
        known.p, L = q.p[:30], q.p[30:]
        for p in L:
            i, y = known._moments(p)
            if len(i):
                err += [((g - y) ** 2).mean() for g in (outlook(new, picture(p)[i]), outlook(known, picture(p)[i]), np.full(y.shape, .5))]
    check("how open is it now", max(err[:2]) < .9 * err[2], "error for a new player %.2f, after 30 holds %.2f of a guess" % (err[0] / err[2], err[1] / err[2]))
    print("%d wrong" % bad)
    return bad


if __name__ == "__main__":
    sys.exit(main() > 0)
