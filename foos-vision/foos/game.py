"""What is happening in the game? Works on the output of tracker.step(), one frame at a time.

Definitions follow the ITSF Standard Matchplay Rules 3.0 (section numbers in brackets).
"""
from collections import deque
import numpy as np
from .moves import lane

POSSESSION_LIMIT = 12.0          # [5] seconds per active possession
# "Ready": how a match begins. The ball lies still at the centre figure of a 5-rod, alone on the field, for this long,
# while most hands are on the rods (somebody may still be drying a hand).
READY = 1.0                      # seconds
READY_AT = .035                  # m beside the centre figure
READY_HANDS = 3                  # rods with a hand on them, at least one of each team (one against one has 4 at most)


class Game:
    def __init__(self, prof, team, near_edge=-.56):
        self.edge = near_edge                                # closest visible Y: beyond it the near goal is hidden
        self.p, self.team = prof, team                       # team: {'L': 'blue', 'R': 'red'}
        self.ys = [(3.5 - i) * prof["rod_spacing"] for i in range(8)]
        self.side = [r["side"] for r in prof["rods"]]
        self.names = [r["name"] for r in prof["rods"]]
        self.feet = [(np.arange(r["figures"]) - (r["figures"] - 1) / 2) * r["pitch"] for r in prof["rods"]]
        rb = prof["ball_diameter"] / 2
        self.reach = np.sqrt(prof["foot_length"] ** 2 - (prof["rod_height"] - rb) ** 2) + .012 + rb   # [29.4] reachable
        self.xmax = prof["field_width"] / 2 - rb
        self.yg = prof["field_length"] / 2
        self.gx = prof["goal_width"] / 2
        self.h = deque(maxlen=240)                           # recent balls: t, x, y
        self.box = deque(maxlen=3000)                        # moments with a ball visible in the far goal box
        self.turns = deque(maxlen=330)                        # recent rod rotations, to recognise a kick
        self.events = []
        self.pos = None                                      # current possession
        self.play = None                                     # ball on its way after leaving a rod
        self.brk = None                                      # ball vanished: goal, off the table, ...?
        self.stop = dict(why="waiting for the ball", t=0.0)
        self.score = dict(red=0, blue=0)
        self.last_control = None
        self.reach_t = self.served = self.lean_t = -9
        self.threat = None                                   # last time the ball came close to a goal
        self.holds = []                                      # every possession: rod, from, to, share of it that a team held four rods
        self.four = False
        self.kicks = []
        self.placed = None                                   # ball lying still on a 5-rod after a hand put it there
        self.held = deque(maxlen=40)                         # moments when both players had a hand on their rods

    # ------------------------------------------------------------ helpers
    def attacks(self, rod):
        """Direction along Y that this rod's team plays: L teams towards the camera."""
        return -1 if self.side[rod] == "L" else 1

    def section(self, x, side):
        """The goal in five equal parts, seen from the attacking player: 1 = nearest post (the side where that
        team holds its handles), 3 = centre, 5 = far post. side: 'L' or 'R', the attacking team."""
        f = (x + self.gx if side == "L" else self.gx - x) / (2 * self.gx)
        return int(np.clip(np.floor(f * 5), 0, 4)) + 1

    def zone(self, y):
        i = int(np.argmin([abs(y - q) for q in self.ys]))
        return i if abs(y - self.ys[i]) <= self.reach else None

    def path(self, x, y, vx, vy, bounces=3):
        """Where would the ball go if nobody touched it? Straight lines, bouncing off the side walls.
        Returns corner points and what is at the end: 'goal', 'end wall' or None (too slow)."""
        pts = [(x, y)]
        if abs(vy) < .15 or np.hypot(vx, vy) < .25:
            return pts, None, None
        end = np.sign(vy) * (self.yg - self.p["ball_diameter"] / 2)
        for _ in range(bounces + 1):
            t = (end - y) / vy
            xe = x + vx * t
            if abs(xe) <= self.xmax:
                pts.append((xe, end))
                return pts, ("goal" if abs(xe) < self.gx - .008 else "end wall"), xe
            wx = np.sign(vx) * self.xmax
            tw = (wx - x) / vx
            y, x, vx = y + vy * tw, wx, -vx * .8
            pts.append((x, y))
        return pts, None, None

    def emit(self, t, kind, **k):
        e = dict(t=round(float(t), 2), kind=kind, **k)
        self.events.append(e)
        return e

    # ------------------------------------------------------------ one frame
    def step(self, s):
        t, b = s["t"], s["ball"]
        n0 = len(self.events)
        if b.get("in_goal"):
            self.box.append(t)
        on = [self.side[i] for i, r in enumerate(s["rods"]) if r.get("hand")]
        self.four = max(on.count("L"), on.count("R")) == 4   # one team holds all its rods: that takes two players
        self.turns.append((t, np.array([r["turn"] for r in s["rods"]]), np.array([r["slide"] for r in s["rods"]]), np.array([r["angle"] for r in s["rods"]])))
        if s["reach_in"]:
            if t - self.reach_t > 2:
                self.emit(t, "hand in table", x=round(s["reach_in"]["x"], 2), y=round(s["reach_in"]["y"], 2))
            stuck = self.h and abs(self.h[-1][2]) < .045 and np.hypot(*self._velocity()) < .25   # dead ball between the 5-rods
            if stuck and self.brk is None and t - self.reach_t > 1:
                self.emit(t, "break", why="dead ball between the 5-rods")
                self.threat, self.served = None, t
            if self.brk is None and t - self.reach_t > 1 and self.h and self.threat and t - self.threat[0] < 7:
                # a hand takes the ball right after a shot: the ball may have been in and come out again,
                # which is still a goal [7]. Where it is put down will tell.
                self.brk = dict(t=self.threat[0], side=self.threat[1], into=False, near=True, hard=.1, x=self.threat[2], y=self.threat[3],
                                play=None, last=self.last_control, tp=None, still=0.0, hand=True, taken=True, rod=self.threat[4], origin=self.threat[5])
                self._close(t)
            self.reach_t = t
            if s["reach_in"]["area"] > 250:                  # somebody leans over the table
                self.lean_t = t
        gone = t - self.h[-1][0] if self.h else 99
        if b["seen"]:
            self._ball(t, b, s)
        else:
            self._no_ball(t, s)
        self._kick_off(t, s, gone)
        return self.events[n0:]

    def _kick_off(self, t, s, gone):
        """The ball is put on a 5-rod by hand, lies still, and is then played [4.1]. The start counts from the
        moment both players have a hand on their rods. "sure" says whether they were ready, see READY above."""
        b, k = s["ball"], self.placed
        on = [self.side[i] for i, r in enumerate(s["rods"]) if r.get("hand")]
        both = len(set(on)) == 2
        self.held.append((t, both))
        if not b["seen"]:
            return
        x, y = b["x"], b["y"]
        if k and np.hypot(x - k["x"], y - k["y"]) > .035:
            wait = k["last"] - k["t0"]
            if wait > .4 and k["hand"] or wait > 6:          # over 6 s: not put there by hand, but waiting for something
                e = self.kicks[-1] if self.kicks else None
                if k["hand"] and e and e["rod"] == k["rod"] and k["t0"] - e["played"] < 2.5:
                    e["played"] = round(k["last"], 1)        # only moved a little into place
                    e["sure"] = e["sure"] or k["sure"]
                else:
                    e = self.emit(k["ready"] if k["ready"] is not None else k["last"], "kick-off" if k["hand"] else "ball waiting", rod=k["rod"],
                                  team=self.team[self.side[k["rod"]]], played=round(k["last"], 1), put=round(k["t0"], 1), sure=k["sure"])
                    if k["hand"]:
                        self.kicks.append(e)
            self.placed = k = None
        z = self.zone(y)
        if k is None:
            if z in (3, 4) and abs(x) < .15 and not s["reach_in"]:
                self.placed = dict(x=x, y=y, rod=z, t0=t, last=t, ready=None, hand=t - self.reach_t < 6 or gone > 1.0, calm=0.0, sure=False)
            return
        # is everybody ready? A short look away does not start the second again, but the time does not count
        at_centre = abs(x - (s["rods"][z]["slide"] or 0)) < READY_AT if z is not None else False
        if not at_centre:
            k["calm"] = 0.0
        elif both and len(on) >= READY_HANDS and not b.get("others"):
            k["calm"] += min(t - k["last"], .2)
            k["sure"] = k["sure"] or k["calm"] >= READY
        k["last"] = t
        if k["hand"] and self.pos and self.pos["rod"] == k["rod"]:
            self.pos["t0"] = t                               # the clock starts when the ball is played, not when it is put down
        both = np.mean([a for u, a in self.held if t - u < .8])
        if s["reach_in"] or both < .15:
            k["ready"] = None                                # somebody is still busy with something else
        elif both > .6 and k["ready"] is None:
            k["ready"] = t

    def kick(self, rod, t, w=.2):
        """How far did this rod turn within a short moment around time t? (degrees)"""
        q = [a[rod] for u, a, _, _ in self.turns if abs(u - t) <= w]
        return max(q) - min(q) if len(q) > 1 else 0.0

    def style(self, rod, t):
        """How the rod moved just before and during the hit. Sideways towards the player = pull, away = push.
        (How the ball was hit and how the handle was held: slowmo.py and grip.py.)"""
        q = [(a[rod], b[rod]) for u, a, b, _ in self.turns if -.45 <= u - t <= .20]
        if len(q) < 4:
            return None
        turned = max(a for a, _ in q) - min(a for a, _ in q)
        side = (q[-1][1] - q[0][1]) * (-1 if self.side[rod] == "L" else 1)
        kind = "pull" if side > .055 else "push" if side < -.055 else "none"
        return dict(move=kind, turned=round(float(turned)), sideways_cm=round(float(side) * 100, 1))

    def _origin(self, side):
        """Where did the ball's last run towards this end of the table begin? -> Y"""
        q = list(self.h)
        i = len(q) - 1
        while i > 0 and (q[i][2] - q[i - 1][2]) * side > -.012 and q[i][0] - q[i - 1][0] < .5:
            i -= 1
        return q[i][2]

    def _hop(self):
        """Speed between the last two sightings: no averaging, so a kick is not smoothed away."""
        if len(self.h) < 2:
            return 0.0
        (t0, x0, y0), (t1, x1, y1) = self.h[-2], self.h[-1]
        v = np.hypot(x1 - x0, y1 - y0) / max(t1 - t0, 1e-3)
        return float(v) if t1 - t0 < .11 and v < 22 else 0.0

    def _hop_v(self):
        if len(self.h) < 2:
            return np.zeros(2)
        (t0, x0, y0), (t1, x1, y1) = self.h[-2], self.h[-1]
        return np.array([x1 - x0, y1 - y0]) / max(t1 - t0, 1e-3)

    def _velocity(self, n=4):
        """Speed over the last few sightings (straight-line fit)."""
        q = [p for p in self.h if self.h[-1][0] - p[0] < .12][-n:]
        if len(q) < 2:
            return np.zeros(2)
        a = np.array(q)
        T = a[:, 0] - a[:, 0].mean()
        return (T[:, None] * (a[:, 1:3] - a[:, 1:3].mean(0))).sum(0) / (T ** 2).sum()

    def _ball(self, t, b, s):
        x, y = b["x"], b["y"]
        if (y > .42 or y < self.edge + .14) and abs(x) < .2 and t - self.reach_t > .5:
            side = float(np.sign(y))
            shot = self.play["rod"] if self.play and self.attacks(self.play["rod"]) == side else None
            if self.threat and t - self.threat[0] < .3 and self.threat[1] == side:   # it may be on its way out again already
                shot, came = shot if self.threat[4] is None else self.threat[4], self.threat[5]
            else:
                came = self._origin(side) if self.h else y
            self.threat = (t, side, x, y, shot, came)
        gone = t - self.h[-1][0] if self.h else 99
        self.h.append((t, x, y))
        if gone > 1.0:                                       # ball is back: a serve or found again
            self._close(t - gone)
            self.play = None
        z = self.zone(y)
        v = self._velocity()
        sp = float(np.hypot(*v))
        if self.brk:
            self._back(t, x, y, sp, gone, s)
        if self.stop and gone < .3 and (sp > .3 or self.pos):
            self.stop = None
        c = self.pos
        if c and z == c["rod"]:
            c["last"] = t
            c["n"] += 1
            c["four"] += self.four
            c["still"] = c["still"] + (t - c["tp"]) if sp < .3 else 0.0
            c["tp"] = t
            if not c["control"] and (c["still"] > .12 or t - c["t0"] > .6):
                c["control"] = True
                self._controlled(t, c)
            if not c["late"] and t - c["t0"] > POSSESSION_LIMIT and c["control"]:
                c["late"] = True
                self.emit(t, "possession over 12 s", rod=c["rod"], team=self.team[self.side[c["rod"]]])
        else:
            if c and (z is not None or abs(y - self.ys[c["rod"]]) > self.reach + .01):
                self._leave(t, x, y, v, s)
            if z is not None and self.play:
                self.play.setdefault("came", {}).setdefault(z, (x, s["rods"][z]["slide"]))
            if z is not None and (self.pos is None or self.pos["rod"] != z):
                self.pos = dict(rod=z, t0=t, tp=t, last=t, n=1, still=0.0, control=False, late=False,
                                vin=sp, x0=x, turn0=s["rods"][z]["turn"], four=int(self.four))
        if self.play:
            self._follow(t, x, y, v, sp, s)

    # ------------------------------------------------------------ possession
    def _controlled(self, t, c):
        rod, tm = c["rod"], self.team[self.side[c["rod"]]]
        pl = self.play
        if pl:
            same = self.side[pl["rod"]] == self.side[rod]
            if pl["rod"] == rod:
                z = self._thrown_back(pl)
                if z is not None:                            # it was stopped, and the shooter has it again
                    self._finish(t, "saved", by=z)
            elif same and not pl["touched"]:
                self._finish(t, "pass", to=rod)
            else:
                self._finish(t, "saved" if self.names[rod] in ("goalkeeper", "2-rod") and not same else "blocked", by=rod)
            if pl["rod"] != rod and not (same and not pl["touched"]):
                hard = c["vin"] > 2.0 or t - pl.get("t_touch", -9) < .5
                self.emit(t, "loose ball caught", rod=rod, team=tm, level="hard" if hard else "easy", speed=round(c["vin"], 1))
        self.play = None
        self.last_control = rod

    def _thrown_back(self, pl):
        """The 3-rod has the ball again at once: was that a shot that came back from a player of the other team? -> that rod, or None"""
        rod = pl["rod"]
        if self.names[rod] != "3-rod" or self.kick(rod, pl["t"], .25) < 45:
            return None
        d = self.attacks(rod)
        z = [k for k in pl.get("came", {}) if self.side[k] != self.side[rod] and self.ys[k] * d > self.ys[rod] * d]
        if not z:
            return None
        if not pl["shot"]:
            pl["shot"] = "on goal"
            if pl["vmax"] < 1.8:                             # nobody saw it fly
                pl["unseen"] = True
        return max(z, key=lambda k: self.ys[k] * d)

    def _close(self, t):
        if self.pos:
            if self.pos["control"]:
                self.holds.append(dict(rod=self.pos["rod"], t0=round(self.pos["t0"], 2), t1=round(max(self.pos["last"], self.pos["t0"]), 2), four=round(self.pos["four"] / self.pos["n"], 2)))
            self.pos = None

    def _leave(self, t, x, y, v, s):
        """The ball left a rod's reach: a pass, a shot or a loose ball?"""
        c = self.pos
        self._close(t)
        rod = c["rod"]
        if c["control"] and t - self.lean_t < .3:
            self.play = None
        elif c["control"]:
            self.play = dict(rod=rod, t=t, wait=t - c["t0"], x=x, y=y, v=v.copy(), vmax=max(float(np.hypot(*v)), self._hop()), touched=False,
                             aim=None, shot=None, turn=abs(s["rods"][rod]["turn"] - c["turn0"]), n=0)
        elif self.play and self.play["rod"] != rod:
            # it passed a rod without being held: did that rod change its direction or slow it down?
            w, u = self.play.get("vi", self.play["v"]), self._hop_v()
            a, b = np.hypot(*w), np.hypot(*u)
            if a > .3 and (b < .4 * a or (w @ u) < .82 * a * b):
                self.play["touched"] = True
                self.play["t_touch"] = t
                self.play.setdefault("toucher", rod)

    def _follow(self, t, x, y, v, sp, s):
        """The ball is moving after a release: is it a shot, and how does it end?"""
        pl = self.play
        pl["n"] += 1
        d = self.attacks(pl["rod"])
        pl["far"] = max(pl.get("far", -9), y * d)            # how close to the opponent's goal did it get?
        if t - pl["t"] < .25 and not pl["touched"]:
            pl["vmax"] = max(pl["vmax"], self._hop())
        if self._hop() > 0:
            pl["vi"] = self._hop_v()
        if "style" not in pl and t - pl["t"] > .2:
            pl["style"] = self.style(pl["rod"], pl["t"])
        if t - pl["t"] < .15 and not pl["touched"] and len(self.h) > 1:
            if sp >= pl.get("vfit", 0) or pl["n"] <= 2:
                pl["vfit"], pl["v"] = max(sp, pl.get("vfit", 0)), v.copy()
            if pl["v"][1] * d > 0:
                _, end, xe = self.path(x, y, *pl["v"])
                if end:
                    pl["aim"], pl["xe"] = end, float(xe)
        ahead = pl["v"][1] * d
        if pl["shot"] is None and ahead > 1.2 and pl["aim"] == "goal" and self.names[pl["rod"]] != "goalkeeper":
            pl["shot"] = "on goal"
        elif pl["shot"] is None and ahead > 2.5 and pl["aim"] == "end wall" and self.names[pl["rod"]] == "3-rod":
            pl["shot"] = "wide"
        if t - pl["t"] > 2.5:
            self._finish(t, "loose")

    def _lane(self, pl, to=None):
        """A pass from the 5-rod to the 3-rod: along the wall, or through a lane? None for other passes"""
        rod = pl["rod"]
        three = 5 if self.side[rod] == "L" else 2
        if self.names[rod] != "5-rod" or to not in (None, three):
            return None
        if three in pl.get("came", {}):
            x, slide = pl["came"][three]
        else:                                                # it never got there: where was it going, and where did the 3-rod wait?
            q = [b[three] for u, _, b, _ in self.turns if pl["t"] - .1 < u < pl["t"] + .3]
            v = pl["v"]
            if not q or v[1] * self.attacks(rod) < .3:
                return None
            x, slide = float(np.clip(pl["x"] + v[0] / v[1] * (self.ys[three] - pl["y"]), -self.xmax, self.xmax)), float(np.median(q))
        return lane(x, slide, self.feet[three], self.xmax)

    def _finish(self, t, how, by=None, to=None):
        """Settle the play that is on its way."""
        pl, self.play = self.play, None
        if not pl:
            return
        rod = pl["rod"]
        tm = self.team[self.side[rod]]
        front = [i for i in range(8) if self.side[i] == self.side[rod] and (self.ys[i] - self.ys[rod]) * self.attacks(rod) > .01]
        if how in ("goal", "unclear"):
            pl["shot"], res = pl["shot"] or "on goal", how
        else:
            d, far = self.attacks(rod), pl.get("far", -9)
            mates = [self.ys[i] * d for i in front]
            beyond = not mates or far > min(mates) + self.reach   # past the next rod of the own team
            reached = far > self.ys[1] - self.reach               # into the opponent's goalkeeper area
            if not pl["shot"] and self.names[rod] == "3-rod" and reached and pl["vmax"] > 1.8:
                pl["shot"] = "on goal"                            # direction unclear, but it had to be stopped
            if pl["shot"] and not beyond and not (pl["vmax"] > 4.5 and how == "blocked"):
                pl["shot"] = None                                 # that was a pass (or an attempt)
                if to is None:
                    z = self.pos["rod"] if self.pos else by
                    if z is not None and self.side[z] == self.side[rod] and z != rod:
                        to = z
                    else:
                        self.emit(pl["t"], "pass lost", rod=rod, team=tm, by=by if by is not None else z, waited=round(pl["wait"], 1), lane=self._lane(pl))
                        by = None
            res = "blocked" if not reached else "saved" if pl["shot"] == "on goal" else "off target"
        if pl["shot"]:
            xe = pl.get("xe")
            self.emit(pl["t"], "shot", rod=rod, team=tm, result=res,
                      speed_kmh=None if pl.get("unseen") else round(pl["vmax"] * 3.6, 1), waited=round(pl["wait"], 1),
                      **(pl.get("style") or self.style(rod, pl["t"]) or {}), aim_x=None if xe is None else round(xe, 3), by=by)
        elif to is None and by is not None and how in ("saved", "blocked") and pl["v"][1] * self.attacks(rod) > .3:
            if self.side[by] == self.side[rod]:
                to = by                                          # touched by an opponent on the way, but it arrived
            else:                                                # nobody stands in front of the 3-rod: that was no pass
                self.emit(pl["t"], "pass lost" if front else "ball lost", rod=rod, team=tm, by=by, waited=round(pl["wait"], 1), lane=self._lane(pl))
        if not pl["shot"] and to in front and pl["vmax"] > .4:       # passes go forward. Slower: it only lay between two rods
            self.emit(pl["t"], "pass", rod=rod, to=to, team=tm, speed_kmh=round(pl["vmax"] * 3.6, 1), waited=round(pl["wait"], 1), touched=pl["touched"] or None,
                      lane=self._lane(pl, to))

    def confirm(self, t):
        """A counter was moved for a goal we were unsure about."""
        for e in self.events:
            if e["kind"] == "possible goal" and abs(e["t"] - t) < .11:
                e["kind"] = "GOAL"
                self.score[e["team"]] += 1
            if e["kind"] == "shot" and e["result"] == "unclear" and abs(e["t"] - t) < 1.5:
                e["result"] = "goal"

    def retract(self, t):
        """The players did not count this goal: take it out of the statistics."""
        for e in self.events:
            if e["kind"] == "GOAL" and abs(e["t"] - t) < .06:
                e["counted"] = False
                self.score[e["team"]] -= 1
            if e["kind"] == "shot" and e["result"] == "goal" and abs(e["t"] - t) < 1.5:
                e["result"] = "unclear"

    # ------------------------------------------------------------ goals and stops
    def _no_ball(self, t, s):
        if not self.h:
            return
        t1, x, y = self.h[-1]
        gone = t - t1
        if self.brk and self.brk.get("taken") and gone > .30 and t1 - self.reach_t > .5 and t1 > self.brk["t"]:
            v = self._velocity()
            if abs(v[1]) > 1.2 and self.path(x, y, *v)[1] == "goal":
                self.brk = None                              # that hand did not take the ball: it was shot now
        if self.brk is None and gone > .30:
            v = self._velocity()
            if self._hop() > np.hypot(*v):                   # the last step says more than the average
                v = self._hop_v()
            side = float(np.sign(y))
            _, end, xe = self.path(x, y, *v)
            left = ((self.yg if y > 0 else -self.edge) - abs(y)) / max(abs(v[1]), .01)
            into = end == "goal" and np.sign(v[1]) == side and left < .5 and abs(y) > .05
            near = (y > .48 or y < self.edge + .09) and abs(x) < self.gx + .05
            # a hard shot can cross the table between two pictures: the ball is gone from the foot
            # of a rod that has just been swung
            hard, rod = 0.0, self.pos["rod"] if self.pos else None
            if self.play and t1 - self.play["t"] < .15 and not (self.pos and self.pos["control"]):
                rod = self.play["rod"]                       # it was on its way from this rod
            if into and rod is not None and self.pos and self.pos["control"] and side == -self.attacks(rod) and np.hypot(*v) < 1.0 and self.kick(rod, t1 + .05) > 45:
                into = False                                 # it only rolled a little towards the own goal, then it was shot the other way
            if rod is not None and self.names[rod] != "goalkeeper" and not into and t1 - self.reach_t > .8 and (
                    self.pos is None or self.pos["control"] or self.play and rod == self.play["rod"]):
                swung = self.kick(rod, t1 + .05) > 45
                hard = {"3-rod": .4, "5-rod": .15, "2-rod": .2}[self.names[rod]] + .15 * swung
                if hard > .3:
                    side, near = float(self.attacks(rod)), False
                    if self.pos and self.pos["rod"] == rod:
                        self.play = dict(rod=rod, t=t1, wait=t1 - self.pos["t0"], x=x, y=y, v=np.zeros(2), vmax=0.0, touched=False,
                                         aim=None, shot="on goal", turn=self.kick(rod, t1 + .05), n=0, unseen=True)
                        self._close(t1)
            pl, u, aimed = self.play, self._hop_v(), False
            if not into and pl and t1 - pl["t"] < .15 and not pl["touched"] and self._hop() > 1.5 and self.names[pl["rod"]] != "goalkeeper" and t1 - self.reach_t > .8:
                # it crosses the whole table: in the last two pictures it flew towards the goal, and it did not come back
                _, end, xe = self.path(x, y, *u)
                aimed = u[1] * self.attacks(pl["rod"]) > 0 and end is not None and abs(xe) < self.gx + .04      # two pictures do not tell the direction exactly
                if aimed:
                    side, pl["shot"], pl["aim"], pl["vmax"] = float(self.attacks(pl["rod"])), "on goal", "goal", max(pl["vmax"], self._hop())
            self.brk = dict(t=t1, side=side, into=into, near=near, hard=hard, x=x, y=y, play=self.play, last=self.last_control, aimed=aimed,
                            still=0.0, tp=None, hand=False)
        if self.brk and "origin" not in self.brk:
            self.brk["origin"] = self._origin(self.brk["side"])
        if self.brk and self.brk.get("play") and "style" not in self.brk["play"]:
            self.brk["play"]["style"] = self.style(self.brk["play"]["rod"], self.brk["play"]["t"])
        if self.brk and not self.brk.get("box") and gone < 1.2:
            # something yellow in the goal box, and it was not there before the ball vanished
            t0 = self.brk["t"]
            now = sum(t0 < u <= t0 + .45 for u in self.box)
            if now >= 1 and sum(t0 - .6 < u < t0 - .12 for u in self.box) < 3 and (self.brk["y"] > .1 or self.brk["hard"] > .3 and self.brk["side"] > 0):
                self.brk["box"], self.brk["side"] = now, 1.0
                first = min(u for u in self.box if u > t0)
                if self.brk.get("play") and first - t0 < .12:    # distance to the goal / time until seen in it
                    v = (self.yg - self.brk["y"]) / (first - t0)
                    if v < 22:
                        self.brk["play"]["vmax"] = max(self.brk["play"]["vmax"], v)
                        self.brk["play"].pop("unseen", None)
        if self.brk and t - self.reach_t < .3:
            self.brk["hand"] = True
        if self.pos and gone > 1.5:
            self._close(t1)
        if gone > 1.5 and not self.stop:
            self.stop = dict(why="ball out of sight", t=t1)

    def _back(self, t, x, y, sp, gone, s):
        """The ball is visible again after a break. Wait until it is served, then decide what happened:
        after a goal the conceding team kicks off from its 5-rod [4.1]; after a ball off the table
        or a dead ball near the goal it is served from a 2-rod [8.2]."""
        k = self.brk
        k["vmax"] = max(k.get("vmax", 0), sp if t - self.reach_t > .3 else 0)
        if k.get("taken") and t - self.reach_t > .8 and sp > 2.0 and k["still"] == 0:
            self.brk = None                                  # play simply went on
            return
        if k["tp"] is None:                                  # first sighting
            k["first"], k["gone"] = t, gone
            if k.get("taken"):
                pass
            elif gone < 14 and np.hypot(x - k["x"], y - k["y"]) < .08 and not (k["hand"] or k["into"] or k.get("box")):
                self.brk = None                              # pinned under a figure all the time
                return
            elif gone < .8 or (gone < 2.5 and np.hypot(x - k["x"], y - k["y"]) < .25 and not (k["hand"] or k["near"] or k["into"])):
                self.brk = None                              # it was only hidden
                return
        dt = 0 if k["tp"] is None else t - k["tp"]
        k["tp"] = t
        if sp < .25 and t - self.reach_t > .15:              # a real ball is seen steadily, a false one now and then
            k["still"] = k["still"] + dt if dt <= .13 else max(0.0, k["still"] - .5 * dt)
        else:
            k["still"] = 0.0
        need = .35 if abs(y) < .55 else 1.2                  # bare wood at the back wall can look like a ball
        if k["still"] < need and t - k["first"] < 12:
            return
        z = self.zone(y)
        self.brk = self.threat = None
        scorer = "L" if k["side"] < 0 else "R"               # L teams score in the near goal
        kick = 4 if scorer == "L" else 3                     # 5-rod of the team that conceded
        sure = .55 * k["into"] + .35 * k["near"] + k["hard"] + (.15 if k["y"] * k["side"] > .15 or k.get("aimed") else -.15)
        if not k["into"] and not k["hand"] and k["vmax"] > 2.0:
            sure -= .5                                       # kicked there by a player, not put there by hand
        if k.get("box") and not any(k["t"] + 1.0 < u < k["t"] + 2.2 for u in self.box):
            sure += .7                                       # the ball was seen inside the goal
        if z == kick:
            sure += .35 + (.1 if abs(x) < .09 else 0)
        elif z in (3, 4):
            sure += .1
        elif k["gone"] > 12 or z is None:                    # after a long pause the serve says little
            sure += .05
        elif z in (0, 1, 6, 7):
            sure -= .35
        if k["t"] - self.served < 2.6:                        # still being put back after the last goal
            self.served = max(self.served, t - 1.0)
            return
        if k.get("taken") and not (z == kick and abs(x) < .18):
            return                                           # just moved or cleaned, no goal
        if sure < .55:
            if k.get("aimed"):                               # a shot all the same. If the counter is moved for it, it was a goal
                now, self.play = self.play, k["play"]
                self._finish(k["t"], "unclear")
                self.play = now
            why = "between the 5-rods" if abs(k["y"]) < .08 and z in (3, 4) else "off the table or dead ball" if z in (1, 6) else "stopped"
            if k["gone"] > 2 or k["hand"]:
                self.emit(k["t"], "break", why=why, seconds=round(t - k["t"], 1), served_from=z,
                          team=None if z is None else self.team[self.side[z]])
            return
        tm, rod = self.team[scorer], None
        pl = k["play"]
        if pl and self.side[pl["rod"]] == scorer:
            now, self.play = self.play, pl
            rod = pl["rod"]
            self._finish(k["t"], "goal" if sure >= .75 else "unclear")
            self.play = now
        else:
            mine = [i for i in range(8) if self.side[i] == scorer]
            near = min(mine, key=lambda i: abs(self.ys[i] - k["origin"]))
            rod = near if abs(self.ys[near] - k["origin"]) < .12 else k["last"]
            if k.get("rod") is not None:                     # in and out again: whoever had shot when it was at the goal
                rod = k["rod"]
        self.served = t
        if sure < .75:                                       # not enough proof: wait for the counter to confirm it
            self.emit(k["t"], "possible goal", team=tm, side=scorer, rod=rod, sure=round(float(sure), 2), kick_off_rod=z, seen=round(t, 1))
            return
        self.score[tm] += 1
        self.emit(k["t"], "GOAL", team=tm, side=scorer, rod=rod, own_goal=rod is not None and self.side[rod] != scorer,
                  sure=round(min(sure, 1), 2), score=dict(self.score), kick_off_rod=z, seen=round(t, 1))
