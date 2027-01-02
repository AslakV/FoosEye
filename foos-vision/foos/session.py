"""Ties everything together: feed it frames, get the table state, events and score."""
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np
from . import fast
from .playtime import Timeline, pauses
from .table import calibrate, find, load_profile, CalibrationError
from .tracker import Tracker
from .beads import BeadReader
from .game import Game
from .match import Match
from .slowmo import SlowMo
from .grip import Grip, opens, settle, vote
from .follow import Follow
from .phases import borders, matches
from .scout import Scout
from .source import shrink

AWAY = 45.0                      # seconds without any hand on the rods: everybody has left the table
DETAIL = ("shot", "pass", "pass lost", "GOAL", "possible goal")      # events that get a close look

GOALS = ("GOAL", "possible goal")
RIGHT_HAND = ("2-rod", "3-rod")                                      # the grip only means something for the right hand


class Session:
    def __init__(self, profile=None, live=False):
        """live: do the close looks in a second thread, so that no camera picture is missed."""
        self.prof = profile or load_profile()
        self.tr = self.game = None
        self.turn, self.wide = 0, False                      # how the picture must be turned; camera beside the table
        self.match = Match()
        self.log = []
        self.n = 0
        self.last = self.thumb = None
        self._g = self._m = 0
        self.ring = deque()                                  # the last seconds as pictures, for the close looks
        self.jobs, self.wait, self.goals = [], [], []
        self.holds = {}                                      # per rod: how the handle was held at its last hits
        self.pool = ThreadPoolExecutor(1) if live else None
        self._play = self._brk = None
        self.shown = None                                    # latest path, for the screen
        self.busy = -9.0
        self.begin = None                                    # time of the first picture
        self.matches, self.parts, self.alone = [], [], []    # matches found so far, practice or match, play by one team only
        self.phase = dict(kind="practice", match=None, game=None, pause=False)
        self._sides, self._told, self._ph = None, [], -99.0
        self.scout = None                                    # the goalies: what do they do again and again?
        self._away = None                                    # since when nobody has had a hand on a rod
        self._glimpsed = None                                # the vanished ball that was judged already
        self.line = Timeline()                               # for the question when the ball was in play

    # ------------------------------------------------------------ start-up
    def setup(self, frames, upright=False):
        """Find the table and learn light and colours from some frames (spread over a few seconds)."""
        frames = [shrink(f) for f in frames]
        if upright:
            cam, err, self.turn, self.wide = find(frames, self.prof, ((0, self.wide),))
        else:
            cam, err, self.turn, self.wide = find(frames, self.prof)
        frames = [shrink(f, self.turn) for f in frames]
        bg = np.median(np.stack(frames), 0).astype(np.uint8)
        self.follow = Follow(cam, self.prof, bg)
        tr = Tracker(cam, self.prof, frames, bg)
        tr.fine_tune(frames)
        new_team = self.tr is None or tr.team != self.tr.team
        self.tr, self.err = tr, err
        old = getattr(self, "slow", None)
        self.slow, self.grip = SlowMo(cam, self.prof, tr), Grip(cam, self.prof, frames)
        if old:
            self.slow.exposures, self.slow.whole = old.exposures, old.whole
        self.ring.clear()
        self.beads = BeadReader(cam, dict(far=tr.team["L"], near=tr.team["R"]))
        if self.game is None or new_team:
            old = self.game
            self.game = Game(self.prof, tr.team, tr.ball.near_edge())
            if old:
                self.game.score = old.score
            self._g = 0
            old, self.scout = self.scout, Scout(self.prof, self.game.ys, tr.team)
            if old:                                          # the teams have changed sides: other goalies
                self.scout.take_over(old)
        return err

    def find_again(self, frames):
        """Find the table again in pictures that are upright already. Keeps everything if it does not work."""
        turn, wide = self.turn, self.wide
        try:
            self.turn = 0
            err = self.setup(frames, upright=True)
            self.turn = turn
            return err
        except CalibrationError:
            self.turn, self.wide = turn, wide

    def moved(self, frame, limit=5.0, find=calibrate):
        """Has the camera or table been moved since setup? None if it cannot be told right now."""
        try:
            cam, err = find(frame, self.prof, self.wide)
        except CalibrationError:
            return None
        P = np.array([[-.36, .5775, .095], [.36, .5775, .095], [-.36, -.41, .095], [.36, -.41, .095]])
        return float(np.abs(cam.project(P) - self.tr.cam.project(P)).max() * 1080 / cam.h) > limit

    # ------------------------------------------------------------ every frame
    def repeated(self, frame):
        """Is this the same picture as before, apart from small compression noise?"""
        s = max(1, round(frame.shape[1] / 240))
        if fast.ON and 1 < s <= 16 and frame.shape[1] <= 4096 and not (frame.shape[1] % s or frame.shape[0] % s):
            small = fast.smaller(frame, s)
        else:
            small = cv2.resize(frame, (frame.shape[1] // s, frame.shape[0] // s), interpolation=cv2.INTER_AREA)
        if self.thumb is not None and self.thumb.shape == small.shape:
            d = cv2.absdiff(small, self.thumb)
            if d.mean() < .4 and d.max() < 24:
                return True
        self.thumb = small
        return False

    def step(self, frame, t):
        # many webcams repeat pictures to reach their official frame rate: a repeat tells nothing new
        frame, moved = shrink(frame, self.turn), []
        if self.repeated(frame) and self.last is not None:
            s = dict(self.last, t=t, events=[], repeat=True)
            s["possession"] = self.possession(t)
            return s
        if self.n % 15 == 7:                                 # has somebody pushed the table?
            f = self.follow
            f.measure(frame, t)
            if f.decide(t, t - self.busy > .4) and f.moves[-1][1] > 2.5:
                moved = [dict(t=round(t, 2), kind="table moved", mm=round(f.moves[-1][1] * f.mm))]
        frame = self.follow.steady(frame)
        s = self.tr.step(frame, t)
        s["frame"] = frame
        if s["ball"]["seen"] and s["ball"]["speed"] > .15 and not s["reach_in"]:
            self.busy = t                                    # the ball rolls: no moment for small corrections
        read = self.beads.read(frame) if self.n % 8 == 0 else None
        self.understand(s, t, read, moved)
        self.line.add(s, self.game.pos)
        self.n += 1
        s["path"] = self.intended_path(s["ball"])
        s["goal_now"] = self.glimpse(t, s)
        self.scout.step(s)
        if any(e["kind"] in ("match started", "table left") for e in s["events"]):
            self.scout.new()
            self.scout.new_shooter()
        q = self.shown                                       # latest shot or goal, for a few seconds
        s["replay"] = q if q and t - q["at"] < (9 if q["goal"] else 2.5) else None
        s["goals"] = self.goals
        self.last = s
        return s

    def understand(self, s, t, read=None, more=()):
        """From places to events: game, counters, match or practice, close looks, statistics."""
        if self.begin is None:
            self.begin = t
        for e in self.game.step(s):
            if e["kind"] in GOALS and self.match.goal(e):
                self.game.confirm(e["t"])
        if read is not None:
            self.match.beads(t, read)
        for e in self.match.events[self._m:]:
            if e["kind"] == "not counted by the players" and e["sure"] < .9:
                self.game.retract(e["t"])
            if e["kind"] == "point" and e["seen"]:
                self.game.confirm(e["t"])
        for e in self.match.events[-12:]:                    # marked, but no goal was seen even after the kick-off
            if e["kind"] == "point" and not e["seen"] and t - e["marked"] > 12 and "tried" not in e:
                e["tried"] = True
                self._from_counter(e)
        if "frame" in s:
            self._remember(s["frame"], s)
        for e in self.game.events[self._g:]:
            if e["kind"] == "kick-off":
                self._from_kick_off(e)
        new = self.game.events[self._g:] + self.match.events[self._m:]
        new += list(more) + self._phase(t, s, new)
        self._g, self._m = len(self.game.events), len(self.match.events)
        for e in new:
            if e["kind"] == "GOAL":
                m = self.match                               # the players' counter counts, not only what we saw
                e["score"] = dict(m.games[-1]["score"]) if m.games and e["t"] < m.games[-1]["t1"] else m.score()
        new = self._details(new, t)
        self.log += new
        s["events"], s["score"], s["sets"] = new, self.match.score(), self.match.sets()
        s["phase"] = self.phase
        s["possession"] = self.possession(t)

    # ------------------------------------------------------------ match or practice?
    def _from_counter(self, p):
        """A goal was marked that we did not see: it must have been that team's last shot before the kick-off."""
        g, k, t = self.game, p["team"], p["t"]
        own = 4 if self.tr.team["L"] == k else 3
        kick = [e["put"] for e in g.kicks if e["rod"] == own and t - 40 < e["put"] < t + 1]
        if g.placed and g.placed["rod"] == own:
            kick.append(g.placed["t0"])
        end = max(kick) if kick else t
        S = [e for e in g.events if e["kind"] == "shot" and end - 25 < e["t"] < end]
        if not S or S[-1]["team"] != k or S[-1]["result"] == "goal" or any(e["kind"] == "GOAL" and abs(e["t"] - S[-1]["t"]) < 3 for e in g.events):
            return
        s = S[-1]
        s["result"] = "goal"
        p["rod"], p["t"] = s["rod"], round(s["t"], 1)
        g.emit(s["t"], "GOAL", team=k, side="L" if own == 4 else "R", rod=s["rod"], own_goal=False, sure=.9, score=dict(g.score), kick_off_rod=own, from_counter=True)

    def _from_kick_off(self, k):
        """A team kicks off after a shot by the other team: that shot was a goal, even if we did not see it. Only
        needed when the other team's counter cannot be read; otherwise the counter tells."""
        g = self.game
        o = next(c for c in self.match.teams if c != k["team"])
        S = [e for e in g.events if e["kind"] == "shot" and k["put"] - 9 < e["t"] < k["put"] - 2]
        if self.match.counter[o] is not None or not S or S[-1]["team"] != o or S[-1]["result"] not in ("saved", "off target", "unclear"):
            return
        if any(e["kind"] == "GOAL" and k["put"] - 16 < e["t"] < k["put"] + 1 for e in g.events):
            return
        s, near = S[-1], "L" if self.tr.team["L"] == o else "R"
        s["result"] = "goal"
        old = next((e for e in g.events if e["kind"] == "possible goal" and abs(e["t"] - s["t"]) < 2), None)
        if old:
            old.update(kind="GOAL", from_kick_off=True)
        else:
            old = g.emit(s["t"], "GOAL", team=o, side=near, rod=s["rod"], own_goal=False, sure=.9, score=dict(g.score), kick_off_rod=k["rod"], from_kick_off=True)
        g.score[o] += 1
        self.match.goal(old)

    def _phase(self, t, s, new):
        """Practice, match or a break between two games? Worked out again whenever something happens."""
        if s["ball"]["seen"]:                                # is only one team playing?
            q = self._sides
            if q is None or t - q[0] > 15:
                if q and q[1] > 60 and min(q[2:]) < .1 * q[1]:
                    self.alone.append(q[0] + 7)
                q = self._sides = [t, 0, 0, 0]
            h = {self.game.side[i] for i, r in enumerate(s["rods"]) if r["hand"]}
            q[1] += 1
            q[2] += "L" in h
            q[3] += "R" in h
        left = []
        q = self._away                                       # has everybody left the table? A hand must be seen for 3 s to count
        if q is None:
            q = self._away = dict(since=t, last=t, busy=0.0, told=False)
        here = sum(bool(r["hand"]) for r in s["rods"]) > 1
        q["busy"] = max(q["busy"] + min(t - q["last"], 1) * (1 if here else -1), 0)
        q["last"] = t
        if q["busy"] > 3:
            q.update(since=t, busy=3.0, told=False)
        elif t - q["since"] > AWAY and not q["told"]:
            q["told"] = True
            left = [self.game.emit(t, "table left", since=round(q["since"], 1))]
        if t - self._ph < (1 if new else 5) and not left:
            return []
        self._ph, out = t, left
        self.matches, self.parts = matches(self.game.events + self.match.events, t, self.alone, begin=self.begin)
        m = self.matches[-1] if self.matches and self.parts[-1]["kind"] == "match" else None
        g = m["games"][-1] if m else None
        self.phase = dict(kind="match" if m and not m["done"] else "over" if m else "practice", match=m and m["no"], game=g and len(m["games"]) + g["done"], pause=bool(g and g["done"]))
        reset = [e["t"] for e in self.match.events[-20:] if e["kind"] in ("new match", "game over", "set point")]
        if not m and reset and any(reset[-1] < e["played"] and e["t"] - reset[-1] < 200 for e in self.game.kicks[-2:]):
            self.phase["kind"] = "maybe"                     # counters at zero and kicked off: probably a match, a goal will tell
        elif not m and any(e["sure"] and t - e["played"] < 120 for e in self.game.kicks[-1:]):
            self.phase["kind"] = "maybe"                     # ball at the centre man and everybody ready
        for m in self.matches:
            k = next((q for q in self._told if abs(q["t0"] - m["t0"]) < 180), None)
            if k is None:
                k = dict(t0=m["t0"], over=False, start=None)
                self._told.append(k)
                if m["from_start"]:
                    k["start"] = dict(t=round(m["t0"], 2), kind="match started", number=m["no"])
                    out.append(k["start"])
                    for c in self.match.teams:               # goals during the practice before it do not count
                        self.match.seen[c] = sum(e["kind"] == "GOAL" and e["team"] == c and e["t"] > m["games"][-1]["t0"] for e in self.game.events)
            k["t0"] = m["t0"]
            if k["start"]:                                   # the right kick-off is sometimes clear only later
                k["start"].update(t=round(m["t0"], 2), number=m["no"])
            sure = max(m["won"].values()) >= 3 or any(e > m["t1"] - 1 for e in borders(sorted(self.game.events + self.match.events, key=lambda e: e["t"]))) or t - m["t1"] > 300 or any(e["kind"] == "new match" and e["t"] > m["t1"] for e in self.match.events)
            if m["done"] and sure and (not k["over"] or m["t1"] > k["t1"] + 60):
                k["over"], k["t1"] = True, m["t1"]
                k["end"] = dict(t=round(m["t1"], 2), kind="match over", number=m["no"], games=m["won"])
                out.append(k["end"])
            elif k["over"]:                                  # the last goal is sometimes recognised only later
                k["end"].update(t=round(m["t1"], 2), games=m["won"])
        return out

    def glimpse(self, t, s):
        """A goal is certain only when the ball is served again, or marked on the counter. For the screen that is too late:
        this tells it one second after the ball vanished, if the ball was followed into the goal. -> an event like GOAL,
        with early=True, or None. It counts nowhere; the real event comes later."""
        g = self.game
        k = g.brk
        if k is None or k is self._glimpsed or k.get("taken") or s["ball"]["seen"] or t - k["t"] < .95 or t - self.begin < 3:
            return None
        J = [j for j in self.jobs if abs(j["t"] - k["t"]) < 1.3 and j["out"]]
        if any(not j["done"] for j in J) and t - k["t"] < 2.5:
            return None
        self._glimpsed = k
        d = int(k["side"]) or 1
        P = [j for j in J if j["path"] and j["d"] == d and j["path"]["entry"] and j["path"]["entry"]["on"] and j["path"]["entry"].get("dist", 1) < .2]
        if not P or t - k["t"] > 4 or k["t"] - g.served < 1.5:
            return None
        if not k["into"] and any(j["path"] and j["path"]["entry"] and not j["path"]["entry"]["on"] for j in J):
            return None                                      # the two looks do not agree
        side = "L" if d < 0 else "R"
        pl = k.get("play")
        rod = pl["rod"] if pl and g.side[pl["rod"]] == side else next((j["rod"] for j in P if g.side[j["rod"]] == side), None)
        e = dict(t=round(float(k["t"]), 2), kind="GOAL", team=self.tr.team[side], side=side, rod=rod, own_goal=False, early=True)
        self._describe(e, [j for j in (self._job("goal", k["t"], .03), self._job("hit", k["t"], 1.3)) if j])
        return e

    # ------------------------------------------------------------ close looks
    def extra(self, frame, t):
        """A live picture that came while another one was being worked on. It is not tracked, but it is kept for
        the close looks: with a fast camera every picture of a shot counts."""
        if self.last is None:
            return None
        frame = shrink(frame, self.turn)
        if self.repeated(frame):
            return None
        frame = self.follow.steady(frame)
        self.ring.append(dict(t=t, im=self.slow.cut(frame), rods=None, ball=dict(seen=False), hand=None))
        return frame                                         # upright and steady, for whoever wants to show it

    @staticmethod
    def _between(clip):
        """Fill in the rods for the pictures that were not tracked, from the ones before and after"""
        k = [i for i, c in enumerate(clip) if c["rods"] is not None]
        if not k or len(k) == len(clip):
            return clip if k else []
        out = []
        for i, c in enumerate(clip):
            if c["rods"] is None:
                a, b = max([j for j in k if j < i] or k[:1]), min([j for j in k if j > i] or k[-1:])
                f = np.clip((c["t"] - clip[a]["t"]) / max(clip[b]["t"] - clip[a]["t"], 1e-3), 0, 1)
                turn = lambda u, v: u + f * ((v - u + np.pi) % (2 * np.pi) - np.pi)
                c = dict(c, rods=[(p[0] + f * (q[0] - p[0]), turn(p[1], q[1])) for p, q in zip(clip[a]["rods"], clip[b]["rods"])])
            out.append(c)
        return out

    def _remember(self, frame, s):
        """Keep the last pictures, and note every hit and every vanished ball for a close look."""
        t, g = s["t"], self.game
        one = dict(t=t, im=self.slow.cut(frame), rods=[(r["slide"], np.radians(r["angle"])) for r in s["rods"]], ball=s["ball"], hand=None)
        i = g.pos["rod"] if g.pos else g.play["rod"] if g.play and t - g.play["t"] < .2 else None
        if i is not None and g.names[i] in RIGHT_HAND:
            one["hand"] = (i,) + self.grip.crop(frame, i, s["rods"][i]["slide"])
            one["third"] = self.n % 3 == 0
        self.ring.append(one)
        while self.ring[0]["t"] < t - 1.7:
            self.ring.popleft()
        if g.play is not None and g.play is not self._play:
            p = self._play = g.play
            d = float(np.sign(p["v"][1])) if abs(p["v"][1]) > .3 else g.attacks(p["rod"])
            self.jobs.append(dict(what="hit", t=p["t"], rod=p["rod"], d=int(d), out=None, done=False))
        if g.brk is not None and g.brk is not self._brk:
            b = self._brk = g.brk
            if b["t"] > t - 1.2:
                rod = b["play"]["rod"] if b.get("play") else b["last"] if b["last"] is not None else (5 if b["side"] < 0 else 2)
                self.jobs.append(dict(what="goal", t=b["t"], rod=rod, d=int(b["side"]) or 1, out=None, done=False))
        for j in self.jobs:
            if j["out"] is None and t >= j["t"] + .42:
                self._start(j)
        self.jobs = [j for j in self.jobs if j["t"] > t - 40]

    def _start(self, j):
        back = .45 if j["what"] == "hit" else .8
        clip = self._between([c for c in self.ring if j["t"] - back <= c["t"] <= j["t"] + .45])
        held = [c for c in self.ring if c["hand"] and c["hand"][0] == j["rod"]]
        hands = [c["hand"][1:] for c in held if c["third"] and j["t"] - 1.0 < c["t"] < j["t"] - .04]

        def every(a, b, gap):                                # hand pictures from a to b seconds after the hit
            out, last = [], -9
            for c in held:
                if a <= c["t"] - j["t"] <= b and c["t"] - last > gap:
                    out.append(c["hand"][1:])
                    last = c["t"]
            return out
        slow, i = self.slow, j["rod"]
        past = ([p for p in self.game.h if p[0] > j["t"] - 2.1], [(u, b[i], a[i]) for u, _, b, a in self.game.turns if u > j["t"] - 2.1])

        def work():
            try:
                if j["what"] == "hit":
                    j["grip"] = vote(hands[-9:])
                    if held:
                        j["opens"] = opens(every(-.6, -.17, .055), every(-.3, .1, .025), self.grip.thumb_low(i), j["grip"][0])
                j["path"] = slow.look(clip, j["rod"], j["t"], j["d"], j["what"] == "goal", j["grip"][0], past)
                if j["what"] == "hit" and not (j["path"] and j["path"]["entry"] and j["path"]["entry"]["on"]):
                    j["faint"] = slow.faint(clip, j["rod"], j["t"], j["d"], j["grip"][0], past)
            finally:
                j["done"] = True
        j["path"], j["grip"], j["opens"], j["out"] = None, (None, 0.0), None, True
        if self.pool:
            self.pool.submit(work)
        else:
            work()

    def _job(self, what, t, tol):
        q = [j for j in self.jobs if j["what"] == what and abs(j["t"] - t) < tol]
        return min(q, key=lambda j: abs(j["t"] - t)) if q else None

    def _details(self, new, t, flush=False):
        """Hold back events until their close look is ready, then add what it found."""
        self.now = t
        out = self.batch = []
        for e in self.wait + new:
            if e["kind"] in DETAIL and "source" not in e:
                j = [self._job("goal" if e["kind"] in GOALS else "hit", e["t"], .03)] + ([self._job("hit", e["t"], 1.3)] if e["kind"] in GOALS else [])
                j = [q for q in j if q]
                if any(not q["done"] for q in j) and not flush and t < e["t"] + 8:
                    continue
                self._describe(e, j)
            out.append(e)
        ids = {id(e) for e in out}
        self.wait = [e for e in self.wait + new if id(e) not in ids]
        return out

    def _via(self, q):
        """What the ball touched on its way, in words"""
        v = []
        for k in q["turns"]:
            if k["angle"] is not None and k["angle"] < 12:
                continue                                     # too small to be sure
            if k["what"] == "figure":
                v.append("%s %s" % (self.tr.rods[k["rod"]].colour, self.tr.rods[k["rod"]].spec["name"]))
            elif k["what"] in ("wall", "post"):
                v.append(k["what"])
        return [a for i, a in enumerate(v) if i == 0 or a != v[i - 1]]

    @staticmethod
    def _moment(e, q):
        """When the ball was hit, and how it rolled along with the foot just before that"""
        if q.get("con") and not q["unseen"]:
            e["hit_at"] = round(q["con"]["t"], 3)
            way = q["carried"] + [list(q["start"])]
            if max(p[0] for p in way) - min(p[0] for p in way) > .015:
                e["roll"] = [[round(float(v), 3) for v in p] for p in way]

    def _hold(self, e, j):
        """Open or closed hand: judged together with the other hits of this rod, so earlier ones may still change"""
        if self.game.names[j["rod"]] not in RIGHT_HAND:
            return
        name, cue = j["grip"][0], j["opens"]
        H = self.holds.setdefault(j["rod"], [])
        if "hold" not in j:
            j["hold"] = dict(t=j["t"], cue=cue, name=name, events=[])
            H.append(j["hold"])
            H.sort(key=lambda h: h["t"])
        j["hold"]["events"].append(e)
        last = H[-40:]
        for h, grip in zip(last, settle([(h["name"], h["cue"]) for h in last], self.grip.thumb_low(j["rod"]))):
            for x in h["events"] if grip else ():
                x["grip"] = grip

    def _describe(self, e, jobs):
        g = self.game
        if e["kind"] not in GOALS:
            if not jobs:
                return
            j = jobs[0]
            q, (grip, share) = j["path"], j["grip"]
            if grip and e["kind"] == "shot" or grip in ("snake", "open", "closed"):
                e["grip"], e["grip_sure"] = grip, round(share, 2)
            self._hold(e, j)
            if not q:
                return
            c = q["con"]
            if q["kind"]:
                e["hit"], e["hit_sure"], e["angle"] = q["kind"], round(q["sure"], 2), round(abs(c["angle"]))
                if c["offset"] is not None:                  # ball's place on the foot, + = on the side it went to
                    e["off_centre_mm"] = round(1000 * c["offset"])
            if q.get("style"):
                e["style"] = q["style"]
            if e["kind"] == "shot" and (q.get("lead") or {}).get("start"):
                e["start"] = q["lead"]["start"]
            if c["speed"] > 1 and e.get("speed_kmh", 0) is not None or e.get("speed_kmh", 0) is None:
                e["speed_kmh"] = round(max(c["speed"] * 3.6, e.get("speed_kmh") or 0), 1)
            if e["kind"] == "shot":
                e["via"] = self._via(q) or None
                if q["entry"] and abs(q["entry"]["x"]) < g.gx + .03 and j["d"] == g.attacks(e["rod"]):
                    e["section"] = g.section(q["entry"]["x"], g.side[e["rod"]])
            e["path"] = [[round(float(v), 3) for v in p] for p in q["points"]]
            self._moment(e, q)
            self.shown = dict(at=self.now, t=e["t"], path=e["path"], turns=q["turns"], team=e["team"], goal=None, roll=e.get("roll"))
            return
        # a goal: the look at the hit shows the whole way; if the ball took longer, the one at the goal shows the end
        near = "L" if e["team"] == g.team["L"] else "R"      # the attacking side
        d = -1 if near == "L" else 1
        best = None
        for j in jobs[::-1]:
            q = j["path"]
            if q and j["d"] == d and q["entry"] and (q["entry"]["on"] or q["entry"]["post"]):
                s = (q["entry"]["how"] == "seen") - 8 * q["entry"]["dist"] + .2 * (j["what"] == "hit")      # nearest to the line
                if best is None or s > best[0]:
                    best = (s, q)
        for j in jobs:
            if j["what"] == "hit" and j["rod"] == e["rod"]:
                if j["path"] and j["path"]["kind"]:
                    e["hit"], e["hit_sure"] = j["path"]["kind"], round(j["path"]["sure"], 2)
                    e["speed_kmh"] = round(j["path"]["con"]["speed"] * 3.6, 1)
                    self._moment(e, j["path"])
                    if j["path"].get("style"):
                        e["style"] = j["path"]["style"]
                if j["grip"][0]:
                    e["grip"] = j["grip"][0]
                if not e.get("early"):
                    self._hold(e, j)
        f = next((j["faint"] for j in jobs if j.get("faint") and j["d"] == d), None)
        if best and f and not e.get("hit") and f["rod"] == e["rod"] and abs(f["x"] - best[1]["entry"]["x"]) < .04:
            # only the end of the way was clear, but the faint trail from the foot leads to the same place
            if f.get("kind"):
                e["hit"], e["hit_sure"] = f["kind"], round(f["sure"], 2)
                self._moment(e, f)
            if abs(best[1]["points"][0][1] - g.ys[e["rod"]]) > .12 and not best[1]["turns"]:
                best = (best[0], dict(best[1], points=f["points"][:2] + best[1]["points"][-1:]))
        if not best:                                         # no clear trail: a faint one is better than nothing
            if not f:
                return
            best = (0, dict(points=f["points"], turns=[], entry=dict(x=f["x"], on=True, post=False, how="faint")))
            e["speed_kmh"] = round(max(3.6 * f["speed"], e.get("speed_kmh") or 0), 1)
            if f["rod"] == e["rod"] and not e.get("hit") and f.get("kind"):
                e["hit"], e["hit_sure"] = f["kind"], round(f["sure"], 2)
                self._moment(e, f)
        q = dict(best[1])
        if e["rod"] is None or g.side[e["rod"]] != near:     # the last rod in control was not the one that scored: who hit it?
            for x, y in q["points"][:-1]:
                i = min((i for i in range(8) if g.side[i] == near), key=lambda i: abs(y - g.ys[i]))
                if abs(y - g.ys[i]) < .11:
                    e["rod"], e["own_goal"] = i, False
                    break
        for j in jobs:                                       # the look at the hit shows more of the way: use it if both agree
            p = j["path"]
            if j["what"] == "hit" and p and p is not best[1] and j["d"] == d:
                gap = np.hypot(*(np.array(p["points"][-1]) - q["points"][0]))
                if p["entry"] and abs(p["entry"]["x"] - q["entry"]["x"]) < .035 and len(p["points"]) >= len(q["points"]):
                    q["points"], q["turns"] = p["points"], p["turns"]
                elif gap < .05 and (q["points"][0][1] - p["points"][-1][1]) * d > -.02:
                    q["points"], q["turns"] = p["points"] + q["points"][1:], p["turns"] + q["turns"]
                break
        room = g.gx - self.slow.R
        x = float(np.clip(q["entry"]["x"], -room, room))
        turns = list(q["turns"])
        if q["entry"]["post"]:
            turns.append(dict(x=float(np.sign(x) * g.gx), y=d * g.yg, what="post", rod=None, angle=None))
        e["section"] = g.section(x, near)
        e["entry_cm"] = round(100 * (x if near == "L" else -x), 1)       # from the centre: - towards the attacking player
        e["entry_seen"] = q["entry"]["how"]
        e["via"] = self._via(dict(turns=turns)) or None
        pts = [[round(float(v), 3) for v in p] for p in q["points"]]
        last = np.array(pts[-1])
        if (d * g.yg - last[1]) * d > .004:
            pts.append([round(x, 3), round(d * g.yg, 3)])
        e["path"] = pts
        if e.get("early"):                                   # only for the screen
            return
        for s in self.log[-40:] + self.batch:                # the shot itself: same section, same speed
            if s["kind"] == "shot" and s["rod"] == e["rod"] and abs(s["t"] - e["t"]) < 1.3:
                s["section"] = s.get("section") or e["section"]
                if e.get("hit") and not s.get("hit"):
                    s["hit"], s["hit_sure"] = e["hit"], e["hit_sure"]
                v = max(s.get("speed_kmh") or 0, e.get("speed_kmh") or 0)
                if v:
                    s["speed_kmh"] = e["speed_kmh"] = v
        if e["kind"] == "possible goal" and q["entry"]["how"] in ("seen", "followed") and q["entry"]["on"] and q["entry"].get("dist", 1) < .12:
            g.confirm(e["t"])                                # followed right up to the goal, and then it was gone: a goal
            e["sure"] = max(e["sure"], .85)
        self.goals.append(e)
        self.shown = dict(at=self.now, t=e["t"], path=pts, turns=turns, team=e["team"], goal=e, roll=e.get("roll") if e.get("roll") and np.hypot(*(np.array(e["roll"][-1]) - pts[0])) < .03 else None)

    def finish(self):
        """At the end of a video: finish the looks that are still open."""
        for j in self.jobs:
            if j["out"] is None:
                self._start(j)
        if self.pool:
            self.pool.shutdown(wait=True)
        new = self._details([], 1e9, True)
        self.game._close(self.last["t"] if self.last else 0)
        t = self.last["t"] if self.last else 0
        self.matches, self.parts = matches(self.game.events + self.match.events, t, self.alone, True, self.begin)
        for m in self.matches:
            if not any(abs(q["t0"] - m["t0"]) < 180 and q["over"] and m["t1"] < q["t1"] + 60 for q in self._told):
                new.append(dict(t=round(m["t1"], 2), kind="match over", number=m["no"], games=m["won"]))
        self.log += new
        return new

    def possession(self, t):
        c = self.game.pos
        if not c:
            return None
        return dict(rod=c["rod"], team=self.tr.team[self.game.side[c["rod"]]], seconds=t - c["t0"], control=c["control"])

    def pauses(self, t0, t1):
        """When was the ball not in play? -> list of (from, to, why), see playtime.py"""
        return pauses(list(self.log), self.line.lines(), t0, t1)

    def intended_path(self, b):
        """Where the ball ends up if nobody touches it, and which rod would meet it first."""
        if not b["seen"] or b["speed"] is None or b["speed"] < .5:
            return None
        pts, end, xe = self.game.path(b["x"], b["y"], b["vx"], b["vy"])
        hit = None
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            for r in sorted(self.tr.rods, key=lambda r: abs(r.y - y0)):
                foot = r.y + r.forward * self.prof["foot_length"] * np.sin(r.theta)
                if (foot - y0) * (foot - y1) < 0 and self.prof["rod_height"] - self.prof["foot_length"] * np.cos(r.theta) < .03:
                    x = x0 + (x1 - x0) * (foot - y0) / (y1 - y0)
                    if np.abs(x - r.slide - r.off - r.foot).min() < .0095 + self.prof["ball_diameter"] / 2:
                        hit = dict(rod=r.i, x=float(x), y=float(foot))
                        break
            if hit:
                break
        return dict(points=pts, end=end, x=xe, first_in_way=hit)
