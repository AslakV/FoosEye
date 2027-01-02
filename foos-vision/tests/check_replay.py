"""Goals, replays and switches of both views, with a made-up video that is played in real time (25 seconds).

  python tests/check_replay.py
"""
import os, sys, tempfile, time
import numpy as np
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
os.environ["FOOSEYE_HOME"] = HOME = tempfile.mkdtemp(prefix="fooseye-test-")
sys.path.insert(0, ROOT)
from check_app import FPS, H, W, FakeSession, bad, check, finish, moment
from foos.app import engine
from foos.app.view import Table
from foos.table import load_profile

LONG, STILL = 23.0, (10.5, 15.5)                             # seconds of the video; in between the picture stands still
GOAL = dict(kind="GOAL", rod=5, own_goal=False, hit="straight", section=1, entry_cm=-8.0, path=[[0, -.16], [-.08, -.61]])
SAY = {7.5: [dict(GOAL, t=3.0, team="blue")],                # certain 4.5 s after the goal, as in real games
       8.8: [dict(kind="kick-off", t=7.0, played=8.7, rod=4)],
       20.0: [dict(GOAL, t=17.0, team="red")]}


class Video:
    fps, i = FPS, 0

    def look_around(self, tell=None):
        return [self.picture(0)] * 3

    def picture(self, t):
        return np.full((H, W, 3), int(40 + 4 * t), np.uint8)

    def read(self):
        t = self.i / FPS
        self.i += 1
        return (t, self.picture(t)) if t < LONG else None

    def close(self):
        pass


class Play(FakeSession):
    """A tracker that knows everything already"""
    def __init__(self, tb):
        super().__init__(tb)
        self.last, self.matches, self.told, self.goals = None, [], set(), dict(red=0, blue=0)
        self.follow = type("F", (), dict(lost=False))
        self.match = type("M", (), dict(score=lambda q: dict(self.goals), sets=lambda q: dict(red=0, blue=0)))()

    def setup(self, F):
        pass

    def still(self, t):
        return STILL[0] < t < STILL[1]

    def step(self, f, t):
        E = [e for u, L in SAY.items() if u <= t and u not in self.told for e in L]
        self.told |= {u for u in SAY if u <= t}
        for e in E:
            if e["kind"] == "GOAL":
                self.goals[e["team"]] += 1
        s = dict(t=t, frame=f, events=E, goal_now=None, ball=dict(vx=0, vy=0), m=dict(moment(t), score=dict(self.goals)))
        if self.still(t):
            s["repeat"] = True
        self.last = s
        return s

    def extra(self, f, t):
        return None if self.still(t) else f

    def moved(self, f, find=None):
        return False

    def finish(self):
        return []


def main():
    prof = load_profile()
    tb = Table.load(dict(camera=[1.2, 0, 2.3, 0, 0, 0, .15, 2.2], width=W, height=H, team=dict(L="blue", R="red"), profile=prof, feet=[[0.0] * r["figures"] for r in prof["rods"]]))
    engine.open_source = lambda *a: (Video(), False, "made up")
    engine.Session = lambda live: Play(tb)
    engine.Ahead = lambda s: s
    engine.moment = lambda s: s["m"]
    engine.numbers.count = lambda se, *a: dict(at=se.last["t"])
    engine.numbers.card = lambda n: dict(kind="stats", title="x", rows=[("n", n["at"], 1, "%.0f" % n["at"], "1")])
    st = engine.Settings()
    st.update(save=False, height=H)
    st["replay"].update(rate=.65)
    st["look_analytics"].update(replay=True)
    g = engine.Engine(st)
    live, ana = g.screens
    for v in g.screens:
        v.out.users = 1
    g.open("x")
    log, seen, ahead, changes, t0 = {}, {}, [], {}, time.time()
    done = set()

    def once(name, when):
        if name not in done and when:
            done.add(name)
            return True

    def picture(v):
        time.sleep(.15)
        return v.out.v[1]
    while time.time() - t0 < 60 and not (g.state == "ended" and g.pos and g.pos >= LONG - .1):
        time.sleep(.01)
        if g.pos is None:
            continue
        S = g.status()
        for e in S["events"]:
            seen.setdefault((e["kind"], e["t"]), g.pos)
        if g.numbers:
            ahead.append(g.numbers["at"] - g.pos)
        for v in g.screens:
            sc = v.scene
            if sc and sc["auto"]:
                log.setdefault((v.name, sc["goal"]), dict(start=g.pos, t0=sc["t0"], jump=False)).update(end=g.pos)
                log[v.name, sc["goal"]]["jump"] |= bool(sc.get("short"))
        if once("points", S["pos"] and S["pos"] > 4):
            changes["points"] = S["score"]
        if once("pause", g.pos > 9.2):                       # a switch while the video is paused
            g.paused = True
            for v, look in ((live, st["look"]), (ana, st["look_analytics"])):
                other = ana if v is live else live
                a, b = picture(v), picture(other)
                look["table"] = not look["table"]
                g.apply()
                c, d = picture(v), picture(other)
                look["table"] = not look["table"]
                g.apply()
                changes[v.name] = a != c, b == d, picture(v) == a
            g.replay(g.last_goal())                          # 6 s after the goal, by hand
            changes["by hand"] = live.scene is not None and live.scene["goal"] == 3.0
            live.stop()
            g.paused = False
        if once("off", g.pos > 16):                          # switched off in one view: the other one still has it
            st["look_analytics"]["replay"] = False
            g.apply()
        if once("later", g.pos > 21.5):                      # an old goal does not come back
            st["look_analytics"]["replay"] = True
            g.apply()
        if g.pos > 18 and live.scene and once("stop", live.scene["goal"] == 17.0 and g.pos > 20.0):
            st["look"]["replay"] = False                     # switched off while it runs: back to the game at once
            g.apply()
            time.sleep(.12)
            changes["stops"] = live.scene is None
    a, b = (log.get((n, 3.0), {}) for n in ("live", "analytics"))
    check("a goal that is certain late is on the list when it is seen", abs(seen.get(("GOAL", 3.0), 99) - 3.0) < .4)
    check("and counts at once", changes.get("points") == dict(red=0, blue=1))
    check("its replay begins 2 s after it, in both views", all(4.8 < q.get("start", 0) < 5.4 for q in (a, b)))
    check("it is over when the ball is played again, without a jump", all(q.get("end", 99) < 9.2 and not q["jump"] for q in (a, b)))
    check("and it shows the shot from the beginning", all(q.get("t0", 9) <= 2.0 for q in (a, b)))
    check("statistics do not know more than the picture shows", ahead and max(ahead) < .5)
    check("a switch works while the video is paused, in one view only", all(changes.get(n) == (True, True, True) for n in ("live", "analytics")))
    check("the last goal can be shown again by hand", changes.get("by hand") is True)
    m, cards = dict(moment(1), phase=dict(kind="match", match=1, game=1, pause=True)), []
    for x, y in ((False, True), (True, False), (False, False)):
        st.update(breaks=x, breaks_analytics=y)
        cards.append([(g._card(v, m) or {}).get("kind") for v in (live, ana)])
    check("statistics between games, each view with its own switch", cards == [[None, "stats"], ["stats", None], [None, None]])
    check("a picture that stands still does not stop the video", g.pos and g.pos > LONG - .5)
    check("no replay where it is switched off, and no old one when it is switched on", ("live", 17.0) in log and ("analytics", 17.0) not in log)
    check("switched off while it runs, it stops", changes.get("stops") is True)
    g.close()
    finish()


if __name__ == "__main__":
    main()
    sys.exit(len(bad) > 0)
