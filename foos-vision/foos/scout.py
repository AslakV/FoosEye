"""What the goalie analysis says, in words, as a picture, and live over the goal."""
import cv2
import numpy as np
from .goalie import DEFENDERS, DIAGONAL, ENOUGH, NAMES, SPOTS, Goalie, Recorder, in_points, outlook, room
from .shooter import Shooter, results
from . import fiverod
from .fiverod import Blocker, Holds, open_ways
from .passer import Passer

GREEN, SAND = (85, 138, 47), (78, 154, 211)                  # FoosEye colours, as blue-green-red


def _pc(v):
    return "%.0f%%" % (100 * v)


def _side(k):
    return ("on the near side", "in the middle", "on the far side")[int(np.argmax(k))]


def tell(h):
    """The report about one goalie as text"""
    o = ["GOALIE %s" % h["name"], "The 3-rod had the ball %d times against this goalie, %d seconds that count." % (h["possessions"], h["seconds"])]
    if not h.get("open"):
        return "\n".join(o + ["Too little to say anything."])
    if not h["enough"]:
        o.append("Fewer than %d times: take all of this as a first guess." % ENOUGH)
    q = h.get("scores")
    if q:
        r, a = q["race"], q["adaption"]
        o += ["", "SCORES   (0 to 100, 50 = the average goalie. In brackets: with other possessions it would have been in here)",
              "  Goal coverage   %s   closed %s of the time, places that are shot at more count more" % (in_points(q["cover"]), _pc(q["cover"]["raw"])),
              "  Hard to read    %s   knowing the habits gives a shooter %.0f points more open goal" % (in_points(q["random"]), 100 * q["random"]["raw"])]
        o.append("  Race            %s" % in_points(r) + ("   %+.0f mm towards the shot after 0.27 s, clearly goes along on %s of %d shots (%s would be chance)" % (r["raw"], _pc(r["goes"]), r["shots"], _pc(r["usual"])) if r["score"] is not None else ""))
        o.append("  Adaption          -" + ("  too few shots to tell" if a is None else "  a place that got twice its share of the shots is then closed %+.0f points more. By luck alone up to %.0f: %s" % (
            100 * a["closer"], 100 * a["chance"], "this goalie adapts." if a["seen"] and a["closer"] > 0 else "not seen (yet).")))
        o.append("  Total           %s   a shooter who knows this goalie finds the goal open %s of the time" % (in_points(q["total"]), _pc(q["total"]["raw"])))
    o += ["", "Near = the side of the shooting player. 1 = post nearest to him, 5 = far post.", "",
          "HOW OFTEN IS EACH SPOT OPEN?   (range: with other possessions it could have been this)"]
    for q in h["open"]:
        o.append("  %-12s %4s  (%s to %s)  %s" % (NAMES[q["spot"] - 1], _pc(q["share"]), _pc(q["low"]), _pc(q["high"]), "#" * round(20 * q["share"])))
    o += ["", "AND WHEN?   (* = more than chance)", "  seconds   " + "".join("%8d" % i for i in range(1, 6)) + "   times"]
    for w in h["when"]:
        if w["possessions"]:
            o.append("  %2d - %2d   " % (w["start"], w["end"]) + "".join("%8s" % ("-" if v is None else _pc(v) + ("*" if u else " ")) for v, u in zip(w["share"], w["unusual"])) + "%8d" % w["possessions"])
    m = h["moves"]
    o += ["", "HOW DOES THE GOALIE MOVE?",
          "  Goalkeeper stands still %s of the time, the 2-rod %s." % (_pc(m["goalie_still"]), _pc(m["man_still"])),
          "  The two %s." % ("mostly slide together" if m["together"] > .4 else "mostly slide against each other" if m["together"] < -.4 else "move on their own"),
          "  Side by side as a wall %s, a hole between them %s, behind each other %s." % (_pc(m["side_by_side"]), _pc(m["apart"]), _pc(m["behind"])),
          "", "WHEN THE 2-ROD CHANGES ITS MAN   (%.1f times in 10 seconds)" % m["changes_per_10s"]]
    for c in h["change"]:
        b = int(np.argmax(c["open_after"]))
        o.append("  Rod slides %s (%d times, usually after %s to %s s): the goalkeeper is then %s, %d of %d times." % (
            c["slides"], c["times"], c["wait"][0], c["wait"][2], _side(c["goalie_after"]), max(c["goalie_after"]), c["times"]))
        o.append("     Open in the half second after it: %s %s." % (NAMES[b], _pc(c["open_after"][b])))
    if not h["change"]:
        o.append("  Too few to say anything.")
    for q in h["before_change"]:
        o.append("  Just before a change: %s (%s, usually %s)." % (q["sign"], _pc(q["before_change"]), _pc(q["usually"])))
    r = h["race"]
    o += ["", "DOES THE GOALIE RACE?"]
    if "z" not in r:
        o.append("  Too few shots with a run-up (%d)." % r["shots"])
    else:
        a, b = r["during_run_mm"], r["after_mm"]
        o.append("  %d shots. Towards the shot: %+.0f mm in the first 0.13 s, %+.0f mm in the next 0.13 s, compared with the usual movement." % (r["shots"], a, b))
        o.append("  " + ("Moves before the shot can have been seen: a good guess, or the shooter is easy to read." if r["z"][0] > 3 else
                         "Yes, but it starts about when a short shot has already been hit. Short and quick beats it, a long run gives it time." if r["z"][1] > 3 else "No clear race."))
    if "starts" in r:
        o.append("  Starts about %.2f s after the ball (%.2f to %.2f)." % (r["starts"], r["starts_low"], r["starts_high"]))
    for q in h["trap"]:
        o.append("  TRAP: %s stands open %s of the time, but only %s when the ball gets there." % (NAMES[q["spot"] - 1], _pc(q["stands_open"]), _pc(q["open_on_arrival"])))
    o += ["", "WHAT TO LOOK FOR"]
    for q in h["reads"]:
        o.append("  %s" % q["signs"])
        o.append("     -> shoot %s: open %s (usually %s). Seen in %d possessions." % (NAMES[q["spot"] - 1], _pc(q["open"]), _pc(q["usually"]), q["possessions"]))
    if not h["reads"]:
        o.append("  Not enough possessions yet (%d are needed)." % ENOUGH)
    if h["reads_held"]:
        o.append("  Such signs, found in one half of the possessions, held %s of the time in the other half (any spot: %s)." % (_pc(h["reads_held"]), _pc(h["average"])))
    t = h.get("test")
    if t:
        o += ["", "HOW EASY TO READ?   (share of moments with an open goal, on possessions not used for learning)",
              "  shoot anywhere              %s" % _pc(t["any_spot"]), "  always the weakest spot     %s" % _pc(t["same_spot"]),
              "  at the widest hole seen     %s" % _pc(t["widest_hole"]), "  knowing the habits          %s" % _pc(t["habits"]),
              "  ... and waiting for the right moment  %s" % _pc(t["habits_best_moments"])]
    return "\n".join(o)


def sheet(h, w=900):
    """The same as a picture: when is which part of the goal open, and what to look for"""
    H = 665
    im = np.full((H, w, 3), (23, 17, 13), np.uint8)
    txt = lambda s, x, y, z=.5, c=(243, 237, 230), t=1: cv2.putText(im, s, (x, y), 0, z, c, t, cv2.LINE_AA)
    txt("Goalie " + h["name"], 24, 38, .85, SAND, 2)
    txt("%d possessions of the 3-rod" % h["possessions"], 24, 62, .45, (170, 160, 150))
    if not h.get("open"):
        return im
    x0, y0, cw, ch = 110, 100, 100, 44

    def cell(x, y, v, mark=False, hh=ch):
        a = np.clip((v - .2) / .7, 0, 1)
        c = tuple(int(v) for v in np.array((34, 27, 22)) * (1 - a) + np.array((110, 190, 70)) * a)
        cv2.rectangle(im, (x + 2, y + 2), (x + cw - 2, y + hh - 2), c, -1)
        txt(_pc(v) + ("*" if mark else ""), x + 28, y + hh // 2 + 6, .55, (255, 255, 255) if a < .75 else (15, 20, 15), 2 if mark else 1)
    for i, n in enumerate(NAMES):
        txt(n, x0 + i * cw + 4, y0 - 8, .42, (200, 190, 180))
        cell(x0 + i * cw, y0, h["open"][i]["share"])
    txt("always", 24, y0 + 28)
    y = y0 + ch + 10
    for q in h["when"]:
        if q["possessions"] < 3:
            continue
        txt("%d-%d s" % (q["start"], q["end"]), 24, y + 28)
        for i, v in enumerate(q["share"]):
            if v is not None:
                cell(x0 + i * cw, y, v, q["unusual"][i])
        y += ch
    y += 10
    for q in h["change"]:
        txt("slid " + q["slides"], 24, y + 28)
        for i, v in enumerate(q["open_after"]):
            cell(x0 + i * cw, y, v)
        y += ch
    if h["change"]:
        txt("half second after changing man", x0, y + 14, .4, (170, 160, 150))
    x = x0 + 5 * cw + 24
    t = h.get("test")
    if t:
        txt("Open goal for a shooter who", x, y0 + 8, .45, (200, 190, 180))
        for i, (n, k) in enumerate((("shoots anywhere", "any_spot"), ("takes the weakest spot", "same_spot"), ("takes the widest hole", "widest_hole"), ("knows the habits", "habits"), ("and waits for it", "habits_best_moments"))):
            yy = y0 + 34 + i * 40
            cv2.rectangle(im, (x, yy + 4), (x + int(230 * t[k]), yy + 14), SAND if k.startswith("habits") else (120, 110, 100), -1)
            txt(n, x, yy, .42)
            txt(_pc(t[k]), x + 195, yy, .42)
    q = h.get("scores")
    if q:
        txt("Scores  (50 = average)", x, 336, .45, (200, 190, 180))
        for i, (n, k) in enumerate((("Goal coverage", "cover"), ("Hard to read", "random"), ("Race", "race"), ("Total", "total"))):
            yy, v = 362 + i * 36, q[k]
            txt(n, x, yy, .42)
            if v["score"] is None:
                txt("-", x + 195, yy, .42)
                continue
            at = lambda p: x + int(2.3 * p)
            cv2.rectangle(im, (x, yy + 6), (at(100), yy + 14), (45, 38, 32), -1)
            cv2.rectangle(im, (at(v["low"]), yy + 6), (at(v["high"]), yy + 14), (95, 84, 74), -1)
            cv2.rectangle(im, (at(v["score"]) - 2, yy + 4), (at(v["score"]) + 2, yy + 16), SAND, -1)
            txt(str(v["score"]), x + 195, yy, .5, (243, 237, 230), 2)
        a = q["adaption"]
        txt("Adaption: " + ("too few shots" if a is None else "seen" if a["seen"] and a["closer"] > 0 else "not seen yet"), x, 510, .42)
    y = 528
    txt("What to look for", 24, y, .6, SAND, 2)
    for q in h["reads"]:
        y += 30
        txt("%s  ->  %s, open %s" % (q["signs"].replace(": ", " "), NAMES[q["spot"] - 1], _pc(q["open"])), 24, y, .47)
    return im


def over_goal(o, tr, rod, now, soon, k=1):
    """Live, over the goal that the 3-rod is shooting at. A frame: open right now. A bar: how likely it is
    open if the shooter decides now (green from 75 %)."""
    e, y = (1, -1) if rod == 5 else (-1, 1)
    Y = y * tr.prof["field_length"] / 2
    for i, u in enumerate(SPOTS):
        a, b = (tr.cam.project(np.array([e * u + d, Y, .0])) for d in (-.017, .017))
        x0, x1, yy = int(min(a[0], b[0])), int(max(a[0], b[0])), int((a[1] + b[1]) / 2)
        top = yy - 34 * k
        cv2.rectangle(o, (x0, top), (x1, yy), (30, 30, 30), -1)
        if soon is not None:
            v = float(soon[i])
            cv2.rectangle(o, (x0, yy - int(34 * k * v)), (x1, yy), (90, 200, 60) if v >= .75 else (60, 130, 140), -1)
        if now[i] > 0:
            cv2.rectangle(o, (x0, top), (x1, yy), (255, 255, 255), k)
    return o


def side_of(rod):
    """Whose goalie is it? 'L' or 'R' team of the defenders against this 3-rod"""
    return "R" if DEFENDERS[rod][0] == 6 else "L"


class Scout:
    """Watches both goalies and both shooters while the game goes on, and the 5-rods: who passes, and who defends against it.
    step(s) after every picture; s["scout"] (goal) and s["ways"] (5-rod) are what the screen shows."""
    def __init__(self, prof, ys, team):
        self.rec, self.team, self.no = Recorder(prof, ys), team, {5: 0, 2: 0}
        self.old, self.now = [], {}
        self.old_men, self.men, self.man_no = [], {}, {5: 0, 2: 0}
        self.last = 5                                        # the 3-rod that had the ball last
        self.holds = Holds(prof, ys)
        self.old_five, self.passers, self.blockers = [], {}, {}      # by the 5-rod that has the ball
        self.new()
        self.new_shooter()

    def new_shooter(self, rod=None):
        """Another person shoots now (new match, everybody left, or key s)"""
        for r in (5, 2) if rod is None else (rod,):
            m = self.men.get(r)
            five = self.passers.get(3 if r == 5 else 4), self.blockers.get(4 if r == 5 else 3)      # the same player on the 5-rod
            if m is None or m.p or any(q.p for q in five):
                if m and m.p:
                    self.old_men.append(m)
                self.old_five += [q for q in five if q and q.p]
                self.man_no[r] += 1
                name = "%s %d" % (self.team["L" if side_of(r) == "R" else "R"], self.man_no[r])
                self.men[r] = Shooter(name)
                # he also has the 5-rod of his team: he passes with it, and defends with it
                self.passers[3 if r == 5 else 4], self.blockers[4 if r == 5 else 3] = Passer(name), Blocker(name)

    def take_over(self, old):
        """The teams have changed sides: other players from now on, but what is known is kept"""
        self.old, self.old_men = old.all(), old.old_men + [m for m in old.men.values() if m.p]
        self.old_five = old.old_five + [q for D in (old.passers, old.blockers) for q in D.values() if q.p]

    def fives(self, log):
        """-> (all defenders, all passers) of the 5-rods. log: the events of the game, they tell what became of the passes"""
        L = [q for q in self.old_five + list(self.passers.values()) + list(self.blockers.values()) if q.p]
        B, P = [q for q in L if isinstance(q, Blocker)], [q for q in L if isinstance(q, Passer)]
        for q in L:
            fiverod.results(q.p, log)
        for b in B:
            b.played()                                       # also tells which ways were tried, for the adaption
        return B, P

    def shooters(self, log):
        """All shooters. log: the events of the game, they tell which shots were goals"""
        S = [m for m in self.old_men + list(self.men.values()) if m.p]
        for m in S:
            results(m.p, log)
            m.shots()                                        # also tells the goalies where they were shot at
        return S

    def new(self, rod=None):
        """Another person defends now (new match, everybody left, or key g): start with an empty sheet"""
        for r in (5, 2) if rod is None else (rod,):
            g = self.now.get(r)
            if g is None or g.p:
                if g:
                    self.old.append(g)
                self.no[r] += 1
                self.now[r] = Goalie("%s %d" % (self.team[side_of(r)], self.no[r]))

    def step(self, s):
        self._five(s)
        rod = self.rec.now
        p = self.rec.step(s)
        if p is not None:
            self.now[rod].add(p)
            self.men[rod].add(p, self.now[rod])
        rod = self.rec.now
        self.last = rod or self.last
        s["scout"] = None
        if rod is None or s.get("repeat"):
            return p
        q = self.rec.rows[-6:]
        if len(q) < 4 or not q[-1][8]:
            return p
        t, g, m = np.array([v[0] for v in q]), np.array([v[1] for v in q]), np.array([v[2:4] for v in q])
        j = int(np.abs(t - (t[-1] - .1)).argmin())           # speeds over the last tenth of a second, as in picture()
        dt = max(t[-1] - t[j], 1e-3)
        b = next((v[4] for v in self.rec.rows[:-40:-1] if np.isfinite(v[4]) and t[-1] - v[0] < 1), None)      # behind a hand or a figure: where it was last seen
        sl = m.mean(1)
        soon, side, G = None, None, self.now[rod]
        if b is not None and t[-1] - self.rec.rows[self.rec.first - 1][0] > .3:      # not while the ball just rolls by
            x = [g[-1] / .03, sl[-1] / .05, np.clip((g[-1] - g[j]) / dt, -1.2, 1.2) / .35, np.clip((sl[-1] - sl[j]) / dt, -1.5, 1.5) / .5, b / .05]
            soon, side = outlook(G, x)[0], outlook(G, x, DIAGONAL)[0]
        s["scout"] = dict(rod=rod, now=room(g[-1], m[-1], SPOTS), soon=soon, known=len(G.p), name=G.name,
                          diagonal=dict(now=room(g[-1], m[-1], DIAGONAL), soon=side))
        return p

    def _five(self, s):
        """The same for the 5-rods: which ways past the other one are open now, and when a pass gets there?"""
        H, s["ways"] = self.holds, None
        rod = H.now
        p = H.step(s)
        if p is not None:
            self.blockers[rod].add(p)
            self.passers[rod].add(p, self.blockers[rod])
        rod = H.now
        if rod is None or s.get("repeat"):
            return
        q = H.rows[-24:]
        b = next((v[4] for v in q[::-1] if np.isfinite(v[4]) and q[-1][0] - v[0] < .7), None)
        if len(q) < 4 or not q[-1][6] or b is None:
            return
        t, d = np.array([v[0] for v in q]), np.array([v[1] for v in q])
        side = getattr(H, "side", 1.0)
        H.side = side = 1.0 if b < -.02 else -1.0 if b > .02 else side
        j, h = (int(np.abs(t - (t[-1] - x)).argmin()) for x in (.1, .5))
        soon, B = None, self.blockers[rod]
        if t[-1] - H.rows[H.first - 1][0] > .3:              # not while the ball just rolls by
            x = [side * d[-1] / .025, np.clip(side * (d[-1] - d[j]) / max(t[-1] - t[j], 1e-3), -1.2, 1.2) / .35, side * d[h] / .05]
            soon = fiverod.outlook(B, x)[0]
        s["ways"] = dict(rod=rod, side=side, now=open_ways(side * d[-1]), soon=soon, known=len(B.p), name=B.name)

    def all(self):
        return [g for g in self.old + list(self.now.values()) if g.p]
