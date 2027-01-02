"""Everything that is drawn on the picture that goes out. One picture in, the same picture with graphics out.

What is drawn depends only on the moment, the events around it and the switches (LAYERS). So a live game, a goal replay
and a saved game from last year all look the same.
"""
import os
import cv2
import numpy as np
from ..fiverod import AT as WAYS_AT
from ..goalie import DIAGONAL, SPOTS, facing
from .text import HERE, _mask, panel, paste, put, width

GREEN, SAND, DARK, PANEL, INK, SOFT = (85, 138, 47), (78, 154, 211), (23, 17, 13), (41, 33, 27), (243, 237, 230), (184, 173, 163)
OPEN = (154, 217, 127)                                       # the light green of the trainer
SEE = (.28, .5)                                              # how strong the graph over the goal is: empty part, bar. 1 = nothing behind it can be seen
TEAM = dict(red=(50, 58, 201), blue=(196, 111, 47))
LIGHT = dict(red=(120, 128, 255), blue=(255, 180, 110))

# name, title, what it is, on from the start
LAYERS = [
    ("score", "Scoreboard", "Points and games won of both teams", True),
    ("clock", "Possession clock", "Which rod has the ball, and for how long", True),
    ("trail", "Line behind the ball", "Where the ball has just been", True),
    ("speed", "Ball speed", "Beside the ball, after every shot and pass from 8 km/h", True),
    ("shot", "Type of shot", "Grip, hit, style, speed and result", True),
    ("way", "Way of the shot", "The line of the last shot or goal, with every touch", True),
    ("goal", "Goal banner", "Who scored, how, and where it went in", True),
    ("replay", "Replay after a goal", "Slow motion as soon as a goal is seen", True),
    ("direction", "Where the ball is going", "The line it takes if nobody touches it", False),
    ("rod", "Rod with the ball", "Marks the rod that has the ball", False),
    ("open", "Open goal", "How likely each spot is open for the 3-rod: five straight shots, in front of them the chips back into the centre", False),
    ("ways", "Open ways", "How likely each way past the other 5-rod is open for a pass: at the wall, in the lane, and further in", False),
    ("table", "Small table", "The table from above, in the corner", False),
    ("figures", "Figures", "What the program sees: rods, feet and ball", False),
    ("logo", "FoosEye logo", "Small, at the bottom", True),
]
DEFAULT = {k: on for k, _, _, on in LAYERS}
ANALYTICS = {k: k in ("trail", "speed", "direction", "rod", "open", "ways") for k in DEFAULT}      # the same switches for the analytics view
GRIP = dict(snake="Snake", open="Open hand", closed="Closed hand")
RESULT = {"goal": "goal", "saved": "saved", "blocked": "blocked", "off target": "beside the goal"}
SHOW = dict(shot=3.0, goal=5.0, way=2.6, speed=1.3)                     # seconds on the screen
HITS = ("shot", "GOAL", "pass", "pass lost")                  # events with a speed
FAST = 8                                                     # km/h, from here on the speed is shown beside the ball
_logo = {}


def words(e):
    """A shot in words: ("Snake, squared, pull", "3-rod  34 km/h  saved")"""
    how = [GRIP.get(e.get("grip")) if e["kind"] != "pass" else None, e.get("hit"), e.get("style")]
    how = [str(v) for v in how if v]
    return (", ".join(how)[:1].upper() + ", ".join(how)[1:]) if how else "Shot"


def fade(age, long, into=.18, out=.35):
    return float(np.clip(min(age / into, (long - age) / out), 0, 1))


class Overlay:
    def __init__(self):
        self.look, self.names, self.place, self.limit = dict(DEFAULT), dict(red="Red", blue="Blue"), "left", 15
        self.more = dict(red=0, blue=0)                      # corrections of the score by hand
        self.title = ""                                      # a line above the score, for example the name of the event
        self._board = None                                   # where the scoreboard is: left, bottom and right edge
        self._kept = None                                    # the last card, painted

    # ------------------------------------------------------------ the whole picture
    def draw(self, im, tb, s, events=(), trail=(), replay=None, card=None, extra=None, goal=None, hits=()):
        """im: the picture, changed in place. s: the moment. events: shots and goals. trail: [(t, x, y), ...] of the ball.
        replay: speed of a replay, or None. extra: goals that were just seen but are not on the counter yet.
        goal: the goal that this replay is about. Its banner stays until the replay is over.
        hits: shots, goals and passes, for their speed beside the ball."""
        k, on, t = im.shape[0] / 1080, self.look, s["t"]
        if tb.cam.w != im.shape[1] or tb.cam.h != im.shape[0]:
            tb = tb.scaled(im.shape[1], im.shape[0])
        if on["figures"]:
            self._figures(im, tb, s, k)
        if on["rod"] and s["pos"] and not replay:
            self._rod(im, tb, s, k)
        if on["open"] and s["goalie"] and not replay:
            self._open(im, tb, s["goalie"], k)
        if on["ways"] and s.get("ways") and not replay:
            self._ways(im, tb, s["ways"], k)
        if on["direction"] and s["way"] and s["way"]["end"] and s.get("line", 1) > 0:
            self._direction(im, tb, s["way"], k, s.get("line", 1))
        near = [e for e in events if -.2 < t - e["t"] < 12]
        last = max((e for e in near if e.get("path") and t >= e["t"]), key=lambda e: (e["t"], e["kind"] == "GOAL"), default=None)
        if on["way"] and last:
            a = fade(t - max(e_known(last), last["t"]), SHOW["way"] + (2.4 if last["kind"] == "GOAL" else 0)) if not replay else 1
            self._way(im, tb, last, k, a, t if replay else None)
        if on["trail"] and not (replay and last and on["way"]):
            self._trail(im, tb, trail, t, k)
        if on["speed"]:
            self._speed(im, tb, s, k, hits, t, replay)
        if on["table"]:
            self._table(im, tb, s, k)
        if replay:
            self._badge(im, replay, k)
        elif card:
            CARDS[card["kind"]](self, im, card, k, tb.sides())
        else:
            if on["score"]:
                self._score(im, s, k, extra)
            elif on["clock"]:
                self._clock(im, s, k, 40 * k, 36 * k)
        if not card:
            self._banner(im, tb, near, t, k, replay, goal)
        if on["logo"]:
            self._icon(im, k)
        return im

    # ------------------------------------------------------------ on the table
    def _figures(self, im, tb, s, k):
        w = tb.prof["wall_width"] / 2
        for r, f, q in zip(tb.rods, tb.figures(s), s["rods"]):
            c = LIGHT[r.team]
            self._line(im, tb, [(-w, r.y, r.z), (w, r.y, r.z)], (0, 230, 255) if q[2] else (170, 170, 170), 1.5 * k)
            if f:
                for a, b in zip(*f):
                    cv2.line(im, *(tuple((v * 8).astype(int)) for v in (a, b)), c, max(1, round(3 * k)), cv2.LINE_AA, 3)
                    cv2.circle(im, tuple((a * 8).astype(int)), round(4 * k * 8), (255, 255, 255), -1, cv2.LINE_AA, 3)
        if s["ball"]:
            p = tb.px(*s["ball"], tb.prof["ball_diameter"] / 2)
            e = tb.px(s["ball"][0] + tb.prof["ball_diameter"] / 2, s["ball"][1], tb.prof["ball_diameter"] / 2)
            cv2.circle(im, tuple((p * 8).astype(int)), int(8 * 1.45 * np.hypot(*(p - e))), (90, 230, 120), max(1, round(2.5 * k)), cv2.LINE_AA, 3)

    @staticmethod
    def _line(im, tb, P, c, w):
        cv2.polylines(im, [(tb.cam.project(np.array(P, float)) * 8).round().astype(np.int32)], False, c, max(1, round(w)), cv2.LINE_AA, 3)

    def _rod(self, im, tb, s, k):
        r, w = tb.rods[s["pos"][0]], tb.prof["wall_width"] / 2
        P = tb.cam.project(np.array([(x, r.y + d, .0) for x, d in ((-w, -.03), (w, -.03), (w, .03), (-w, .03))]))
        x, y, a, b = cv2.boundingRect(P.astype(np.int32))
        x, y = max(x, 0), max(y, 0)
        part = im[y:y + b, x:x + a]
        if part.size:
            o = part.copy()
            cv2.fillPoly(o, [((P - [x, y]) * 8).astype(np.int32)], LIGHT[r.team], cv2.LINE_AA, 3)
            cv2.addWeighted(o, .35, part, .65, 0, part)

    def _open(self, im, tb, g, k):
        """The goal the 3-rod is shooting at, like the forecast of the trainer: five bars for the straight shots, and in front of them
        two leaning ones for the chip from the outside back into the centre. The fuller, the more likely it is open when the ball
        gets there; green from 75 %. All of it is see-through, so that the goalie can still be seen."""
        a, v, up = g.get("show", 1), g["soon"], g["rod"] == 2          # up: the ball goes up in the picture, to the far goal
        if not v or a <= 0:
            return
        e, Y = (-1, tb.prof["field_length"] / 2) if up else (1, -tb.prof["field_length"] / 2)
        (cx, y1), h, gap = tb.px(0, Y), 50 * k, 5 * k                  # y1: foot of the five bars
        size = (tb.px(.1, Y)[0] - tb.px(-.1, Y)[0]) / .2               # pixels in one metre
        low = y1 + 2 * k - im.shape[0]                                 # the near goal line can be just below the picture
        if 0 < low < .25 * im.shape[0]:
            y1 -= low
        w = .017 * size
        B = [(cx + e * u * size - w, cx + e * u * size + w, y1, h, 0, p) for u, p in zip(SPOTS, v)]
        d = g.get("diagonal")
        if d and d["soon"]:
            w, foot = .026 * size, y1 + gap + h if up else y1 - h - gap
            for u, p in zip(DIAGONAL.hit, d["soon"]):
                q = 1 if e * u > 0 else -1                             # the side it comes from
                far, mid = q * .058 * size, q * (w / 2 + 2 * k)        # from the middle: the end at the shooter, between two spots, and the end at spot 3
                x, lean = (cx + far, mid - far) if up else (cx + mid, far - mid)
                B.append((x - w / 2, x + w / 2, foot, h, lean, p))
        lo = np.array([min(min(b[0], b[0] + b[4]) for b in B) - 3 * k, min(b[2] - b[3] for b in B) - 3 * k])
        hi = np.array([max(max(b[1], b[1] + b[4]) for b in B) + 3 * k, max(b[2] for b in B) + 3 * k])
        lo, hi = np.maximum(lo, 0).astype(int), np.minimum(hi + 1, im.shape[1::-1]).astype(int)
        part = im[lo[1]:hi[1], lo[0]:hi[0]]
        if not part.size:
            return
        o = part.copy()

        def box(x0, x1, y, h, lean, f, c):                             # f: how much of its height
            P = [(x0, y), (x1, y), (x1 + lean * f, y - h * f), (x0 + lean * f, y - h * f)]
            cv2.fillPoly(o, [((np.array(P) - lo) * 8).round().astype(np.int32)], c, cv2.LINE_AA, 3)
        for *b, p in B:
            box(*b, 1, (0, 0, 0))
        cv2.addWeighted(o, SEE[0], part, 1 - SEE[0], 0, o)
        dark, C = o.copy(), []
        for *b, p in B:
            f = float(np.clip((p - .72) / .06, 0, 1))                  # the colour changes softly too
            C.append(tuple(int(round(u + f * (v - u))) for u, v in zip(SAND, OPEN)))
            box(*b, max(p, .03), C[-1])
        cv2.addWeighted(o, SEE[1], dark, 1 - SEE[1], 0, o)
        for (x0, x1, y, h, lean, p), c in zip(B, C):                   # a clear line at the top of the bar: how full it is
            P = np.array([(x0 + lean * p, y - h * p + k), (x1 + lean * p, y - h * p + k)]) - lo
            cv2.line(o, *(tuple((q * 8).round().astype(int).tolist()) for q in P), c, max(1, round(2 * k)), cv2.LINE_AA, 3)
        part[:] = o if a >= 1 else cv2.addWeighted(o, a, part, 1 - a, 0)

    def _ways(self, im, tb, g, k):
        """Three strips on the field between the 5-rods, on the side of the ball: wall, lane and further in. The fuller, the more
        likely this way is open when a pass gets there; green from 75 %."""
        a, v = g.get("show", 1), g["soon"]
        if not v or a <= 0:
            return
        e, y0 = facing(g["rod"]), tb.rods[g["rod"]].y
        strip = lambda u, f: [(e * g["side"] * (u + d), y0 - e * f_, 0.0) for d, f_ in ((-.0155, .035), (.0155, .035), (.0155, f), (-.0155, f))]
        full = [tb.cam.project(np.array(strip(u, .148))) for u in WAYS_AT]
        uv = np.concatenate(full)
        lo, hi = np.maximum(uv.min(0) - 3 * k, 0).astype(int), np.minimum(uv.max(0) + 3 * k + 1, im.shape[1::-1]).astype(int)
        part = im[lo[1]:hi[1], lo[0]:hi[0]]
        if not part.size:
            return
        o = part.copy()
        fill = lambda P, c: cv2.fillPoly(o, [((P - lo) * 8).round().astype(np.int32)], c, cv2.LINE_AA, 3)
        for P in full:
            fill(P, (0, 0, 0))
        cv2.addWeighted(o, SEE[0], part, 1 - SEE[0], 0, o)
        dark, ends = o.copy(), []
        for u, p in zip(WAYS_AT, v):
            f = float(np.clip((p - .72) / .06, 0, 1))
            c = tuple(int(round(x + f * (y - x))) for x, y in zip(SAND, OPEN))
            P = tb.cam.project(np.array(strip(u, .035 + .113 * max(p, .03))))
            fill(P, c)
            ends.append((P[2:], c))
        cv2.addWeighted(o, SEE[1], dark, 1 - SEE[1], 0, o)
        for P, c in ends:                                              # a clear line at the end of the strip: how full it is
            cv2.line(o, *(tuple(((q - lo) * 8).round().astype(int).tolist()) for q in P), c, max(1, round(2 * k)), cv2.LINE_AA, 3)
        part[:] = o if a >= 1 else cv2.addWeighted(o, a, part, 1 - a, 0)

    def _direction(self, im, tb, w, k, a=1.0):
        P = tb.cam.project(np.c_[np.array(w["points"], float), np.full(len(w["points"]), tb.prof["ball_diameter"] / 2)])
        if a < 1:                                            # fading: draw on a copy of this part
            lo, hi = np.maximum(P.min(0) - 22 * k, 0).astype(int), np.maximum(P.max(0) + 22 * k, 0).astype(int)
            part = im[lo[1]:hi[1], lo[0]:hi[0]]
            if not part.size:
                return
            o = part.copy()
            self._dashes(o, P - lo, w, k)
            cv2.addWeighted(o, a, part, 1 - a, 0, part)
        else:
            self._dashes(im, P, w, k)

    @staticmethod
    def _dashes(im, P, w, k):
        c = (120, 235, 140) if w["end"] == "goal" else (235, 235, 235)
        for a, b in zip(P, P[1:]):                           # dashes
            n = max(1, int(np.hypot(*(b - a)) / (18 * k)))
            for i in range(n):
                u, v = a + (b - a) * i / n, a + (b - a) * (i + .55) / n
                cv2.line(im, tuple((u * 8).astype(int)), tuple((v * 8).astype(int)), c, max(1, round(3 * k)), cv2.LINE_AA, 3)
        d = P[-1] - P[-2]
        d = d / max(np.hypot(*d), 1e-6)
        n = np.array([-d[1], d[0]])
        tip = P[-1]
        cv2.fillPoly(im, [(np.array([tip, tip - 18 * k * d + 9 * k * n, tip - 18 * k * d - 9 * k * n]) * 8).astype(np.int32)], c, cv2.LINE_AA, 3)

    def _trail(self, im, tb, trail, t, k, long=.55):
        P = [q for q in trail if 0 <= t - q[0] <= long]
        if len(P) < 2:
            return
        z = tb.prof["ball_diameter"] / 2
        uv = tb.cam.project(np.array([(x, y, z) for _, x, y in P]))
        lo, hi = np.maximum(uv.min(0) - 14 * k, 0).astype(int), (uv.max(0) + 14 * k).astype(int)
        part = im[lo[1]:hi[1], lo[0]:hi[0]]
        if not part.size:
            return
        for low, up in ((0, .5), (.5, 1)):                   # the older half is paler
            o = part.copy()
            for i in range(1, len(P)):
                f = 1 - (t - P[i][0]) / long
                if low <= f <= up and P[i][0] - P[i - 1][0] < .2:
                    cv2.line(o, *(tuple(((q - lo) * 8).astype(int)) for q in (uv[i - 1], uv[i])), (110, 240, 255), max(1, round((2 + 7 * f) * k)), cv2.LINE_AA, 3)
            a = .35 if low == 0 else .75
            cv2.addWeighted(o, a, part, 1 - a, 0, part)

    def _way(self, im, tb, e, k, alpha, upto=None):
        """The line of a shot. In a replay it grows with the ball."""
        if alpha <= 0:
            return
        P = np.array(e["path"], float)
        z = tb.prof["ball_diameter"] / 2
        uv = tb.cam.project(np.c_[P, np.full(len(P), z)])
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        if upto is not None:
            v = max(e.get("speed_kmh") or 20, 8) / 3.6
            go = (upto - (e.get("hit_at") or e["t"])) * v
            if go <= 0:
                return
            if go < L[-1]:
                i = int(np.searchsorted(L, go))
                uv = np.r_[uv[:i], [uv[i - 1] + (uv[i] - uv[i - 1]) * (go - L[i - 1]) / max(L[i] - L[i - 1], 1e-6)]]
        lo, hi = np.maximum(uv.min(0) - 30 * k, 0).astype(int), (uv.max(0) + 30 * k).astype(int)
        part = im[lo[1]:hi[1], lo[0]:hi[0]]
        if not part.size or len(uv) < 2:
            return
        o, q = part.copy(), ((uv - lo) * 8).round().astype(np.int32)
        goal = e["kind"] == "GOAL"
        cv2.polylines(o, [q], False, (20, 20, 20), max(1, round(9 * k)), cv2.LINE_AA, 3)
        cv2.polylines(o, [q], False, (110, 240, 255) if goal else (255, 255, 255), max(1, round(5 * k)), cv2.LINE_AA, 3)
        for c in q[1:-1]:
            cv2.circle(o, tuple(int(v) for v in c), round(8 * k * 8), (255, 255, 255), -1, cv2.LINE_AA, 3)
        cv2.circle(o, tuple(int(v) for v in q[0]), round(7 * k * 8), LIGHT[e["team"]], -1, cv2.LINE_AA, 3)
        if goal and len(uv) == len(P):
            cv2.circle(o, tuple(int(v) for v in q[-1]), round(15 * k * 8), (255, 255, 255), max(1, round(3 * k)), cv2.LINE_AA, 3)
            cv2.circle(o, tuple(int(v) for v in q[-1]), round(7 * k * 8), TEAM[e["team"]], -1, cv2.LINE_AA, 3)
        cv2.addWeighted(o, alpha, part, 1 - alpha, 0, part)

    def _speed(self, im, tb, s, k, hits, t, replay):
        """After a shot or a pass its speed, for a second. The ball itself is measured so fast only in one or two pictures, which
        nobody can read. Without a hit: what is measured now."""
        at = lambda e: e["t"] if replay else max(e["t"], e_known(e))
        e = max((e for e in hits if (e.get("speed_kmh") or 0) >= FAST and 0 <= t - at(e) < SHOW["speed"]), key=lambda e: e["t"], default=None)
        b, v = s["ball"] or s["last"], e["speed_kmh"] if e else (s["speed"] or 0) * 3.6 if s["ball"] else 0
        if not b or v < FAST:
            return
        a, p = fade(t - at(e), SHOW["speed"], .06, .3) if e else 1, tb.px(*b, tb.prof["ball_diameter"] / 2)
        n, u = width("%.0f" % v, int(24 * k)), width("km/h", int(15 * k), False)
        w = n + u + 26 * k
        x = p[0] + 30 * k if p[0] + 30 * k + w < im.shape[1] else p[0] - 30 * k - w
        panel(im, x, p[1] - 17 * k, w, 34 * k, DARK, a, r=17 * k, see=.8)
        put(im, "%.0f" % v, x + 12 * k, p[1], 24 * k, alpha=a)
        put(im, "km/h", x + 17 * k + n, p[1] + 2 * k, 15 * k, SOFT, False, alpha=a)

    # ------------------------------------------------------------ around the table
    def _score(self, im, s, k, extra):
        """Both teams under each other: games won, points"""
        name = {c: (self.names.get(c) or c.capitalize())[:26] for c in ("red", "blue")}
        z, h, pt = int(25 * k), 50 * k, {c: max(0, s["score"][c] + self.more[c] + sum(e["team"] == c for e in extra or ())) for c in ("red", "blue")}
        nw = max([width(v, z) for v in name.values()] + [130 * k])
        W = nw + 164 * k
        x, y = {"left": 40 * k, "right": im.shape[1] - 40 * k - W, "middle": (im.shape[1] - W) / 2}[self.place], 34 * k
        ph = s["phase"]
        note = "Game %d" % ph["game"] if ph["kind"] == "match" and ph.get("game") else dict(over="Match over", maybe="Match starting").get(ph["kind"], "Practice")
        note = "  ".join(v for v in (self.title, note) if v)
        w = width(note, int(17 * k), False) + 24 * k
        panel(im, x, y, max(w, 90 * k), 34 * k, GREEN, r=8 * k)
        put(im, note, x + 12 * k, y + 14 * k, 17 * k, bold=False)
        y += 28 * k
        panel(im, x, y, W, 2 * h + 2 * k, DARK, r=9 * k, see=.92)
        for i, c in enumerate(("red", "blue")):
            yy = y + i * (h + 2 * k)
            panel(im, x, yy, 12 * k, h, TEAM[c], r=5 * k)
            put(im, name[c], x + 26 * k, yy + h / 2, z, INK)
            cv2.rectangle(im, (int(x + W - 116 * k), int(yy + 6 * k)), (int(x + W - 66 * k), int(yy + h - 6 * k)), PANEL, -1)
            put(im, s["sets"][c], x + W - 91 * k, yy + h / 2, 23 * k, SOFT, align="centre")
            panel(im, x + W - 60 * k, yy + 4 * k, 54 * k, h - 8 * k, GREEN, r=6 * k)
            put(im, pt[c], x + W - 33 * k, yy + h / 2, 29 * k, align="centre")
        self._board = x, y + (2 * h + 2 * k) + (50 * k if self.look["clock"] else 0), x + W
        if self.look["clock"]:
            self._clock(im, s, k, x, y + 2 * h + 12 * k, W)

    def _clock(self, im, s, k, x, y, W=None):
        c = s["pos"]
        if not c or not c[2]:
            return
        W, team, v = W or 330 * k, None, c[1]
        from_rod = getattr(self, "rods", None)
        team, name = from_rod[c[0]] if from_rod else ("red", "")
        panel(im, x, y, W, 40 * k, DARK, r=9 * k, see=.85)
        f, late = min(v / self.limit, 1), v > self.limit - 3
        panel(im, x, y + 34 * k, max(W * f, 6 * k), 6 * k, SAND if late else GREEN, r=3 * k)
        cv2.circle(im, (int(x + 20 * k), int(y + 17 * k)), round(7 * k), TEAM[team], -1, cv2.LINE_AA)
        put(im, name, x + 36 * k, y + 17 * k, 19 * k, INK, False)
        put(im, "%.1f s" % v, x + W - 12 * k, y + 17 * k, 20 * k, SAND if late else INK, align="right")

    def _banner(self, im, tb, near, t, k, replay, goal=None):
        """The last shot or goal, at the bottom"""
        if self.look["goal"] and goal:
            return self._goal(im, tb, goal, k, 1)
        G = [e for e in near if e["kind"] == "GOAL"]
        if self.look["goal"] and G and not replay:
            e = max(G, key=lambda e: e["t"])
            a = fade(t - max(e["t"], e_known(e)), SHOW["goal"])
            if a > 0:
                return self._goal(im, tb, e, k, a)
        S = [e for e in near if e["kind"] in ("shot", "GOAL")]
        if self.look["shot"] and S:
            e = max(S, key=lambda e: (e["t"], e["kind"] == "GOAL"))
            a = 1 if replay and t > e["t"] else fade(t - max(e["t"] + .1, e_known(e)), SHOW["shot"])
            if a > 0:
                self._shot(im, tb, e, k, a)

    def _shot(self, im, tb, e, k, a):
        how = words(e)
        L = [tb.names[e["rod"]] if e.get("rod") is not None else None, "%.0f km/h" % e["speed_kmh"] if e.get("speed_kmh") else None,
             "goal" if e["kind"] == "GOAL" else RESULT.get(e.get("result"))]
        low = "   ".join(v for v in L if v)
        W = max(width(how, int(30 * k)), width(low, int(21 * k), False)) + 58 * k
        x, y = 40 * k, im.shape[0] - 150 * k
        panel(im, x, y, W, 96 * k, DARK, a, 10 * k, .92)
        panel(im, x, y, 12 * k, 96 * k, TEAM[e["team"]], a, 5 * k)
        put(im, how, x + 30 * k, y + 33 * k, 30 * k, INK, alpha=a)
        put(im, low, x + 30 * k, y + 70 * k, 21 * k, SOFT, False, alpha=a)

    def _goal(self, im, tb, e, k, a):
        own = e.get("own_goal")
        rod = tb.names[e["rod"]] if e.get("rod") is not None else None
        L = ["own goal" if own else rod, words(e) if words(e) != "Shot" else None, "%.0f km/h" % e["speed_kmh"] if e.get("speed_kmh") else None]
        low = "   ".join(v for v in L if v)
        name = self.names.get(e["team"]) or e["team"].capitalize()
        big, w1 = "GOAL", width("GOAL", int(64 * k))
        n = width(name, int(34 * k))
        q = 170 * k if e.get("entry_cm") is not None else 0
        W = w1 + 70 * k + max(n, width(low, int(22 * k), False)) + 50 * k + q
        x, h = (im.shape[1] - W) / 2, 124 * k
        y = self._free(im, tb, e["team"], k, x, W, h)
        panel(im, x, y, W, h, DARK, a, 14 * k, .95)
        panel(im, x, y, w1 + 44 * k, h, TEAM[e["team"]], a, 14 * k)
        put(im, big, x + 22 * k, y + h / 2, 64 * k, alpha=a)
        put(im, name, x + w1 + 70 * k, y + 42 * k, 34 * k, INK, alpha=a)
        put(im, low, x + w1 + 70 * k, y + 86 * k, 22 * k, SOFT, False, alpha=a)
        if q and a > .5:                                     # where it went in, as the camera sees it
            gx, gy, gw, gh = x + W - q + 2 * k, y + 34 * k, 140 * k, 56 * k
            flip = 1 if e["team"] == tb.team["L"] else -1
            for i in range(5):
                on = e.get("section") == (i + 1 if flip > 0 else 5 - i)
                panel(im, gx + i * gw / 5 + 1, gy, gw / 5 - 2, gh, GREEN if on else PANEL, r=2 * k)
            cv2.polylines(im, [np.array([(gx, gy + gh), (gx, gy), (gx + gw, gy), (gx + gw, gy + gh)]).astype(np.int32)], False, (255, 255, 255), max(2, round(4 * k)), cv2.LINE_AA)
            cv2.circle(im, (int(gx + gw / 2 + flip * e["entry_cm"] / 20 * gw), int(gy + gh - 13 * k)), round(11 * k), (110, 240, 255), -1, cv2.LINE_AA)

    def _free(self, im, tb, team, k, x, w, h):
        """Where the goal banner stands: at the bottom, but not over the goal that the ball goes into. Then it is at the top. The same
        place before and during the replay."""
        low, d = im.shape[0] - 190 * k, -1 if team == tb.team["L"] else 1
        Y = d * tb.prof["field_length"] / 2
        P = np.array([tb.px(a, Y - d * b, c) for a in (-.12, .12) for b in (0, .12) for c in (0, .1)])
        (a, b), (c, f) = P.min(0), P.max(0)
        if c < x or a > x + w or f < low or b > low + h:
            return low
        q = self._board if self.look["score"] else None      # below the scoreboard, if they would touch
        return 34 * k if q is None or q[2] < x - 10 * k or q[0] > x + w + 10 * k else q[1] + 14 * k

    def _badge(self, im, rate, k):
        w = width("REPLAY", int(30 * k)) + 76 * k
        x, y = im.shape[1] - w - 40 * k, 34 * k
        panel(im, x, y, w, 56 * k, SAND, r=10 * k)
        cv2.fillPoly(im, [((np.array([(20, 16), (20, 40), (40, 28)]) * k + [x, y]) * 8).astype(np.int32)], DARK, cv2.LINE_AA, 3)
        put(im, "REPLAY", x + 54 * k, y + 28 * k, 30 * k, DARK)

    def _table(self, im, tb, s, k):
        p, H = tb.prof, 330 * k
        u = H / 1.3
        W, cx, cy = .80 * u, im.shape[1] - 40 * k - .40 * u, im.shape[0] - 80 * k - H / 2
        P = lambda x, y: (cx + x * u, cy - y * u)
        panel(im, cx - W / 2, cy - H / 2, W, H, DARK, r=10 * k, see=.8)
        fx, fy = p["field_width"] / 2, p["field_length"] / 2
        a, b = P(-fx, fy), P(fx, -fy)
        cv2.rectangle(im, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), (92, 112, 74), -1)
        for y in (fy, -fy):
            a, b = P(-p["goal_width"] / 2, y), P(p["goal_width"] / 2, y)
            cv2.line(im, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), (255, 255, 255), max(2, round(4 * k)))
        for r, q in zip(tb.rods, s["rods"]):
            a, b = P(-fx, r.y), P(fx, r.y)
            cv2.line(im, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), (200, 200, 200), max(1, round(1.5 * k)), cv2.LINE_AA)
            for x in r.off if q[0] is not None else ():
                c = P(q[0] + x, r.y)
                cv2.circle(im, (int(c[0] * 8), int(c[1] * 8)), int(6 * k * 8), LIGHT[r.team], -1, cv2.LINE_AA, 3)
        b = s["ball"] or s["last"]
        if b:
            c = P(*b)
            cv2.circle(im, (int(c[0] * 8), int(c[1] * 8)), int(7 * k * 8), (60, 230, 250), -1 if s["ball"] else 2, cv2.LINE_AA, 3)

    def _icon(self, im, k):
        n = max(16, int(46 * k))
        if n not in _logo:
            q = cv2.imread(os.path.join(HERE, "web", "icon.png"), cv2.IMREAD_UNCHANGED)
            _logo[n] = None if q is None else cv2.resize(q, (n, n), interpolation=cv2.INTER_AREA)
        if _logo[n] is not None:
            paste(im, _logo[n], im.shape[1] - 24 * k - n, im.shape[0] - 22 * k - n, .9)

    # ------------------------------------------------------------ whole cards, for breaks
    def _whole(self, im, k, key, title, w, h, paint):
        """A card in the middle of the picture. It is painted once, and again only when something on it changes"""
        cv2.convertScaleAbs(im, im, .45, 0)
        W, H, r = int(w * k), int(h * k), int(18 * k)
        key = (key, title, W, H, tuple(self.names.items()))
        if self._kept is None or self._kept[0] != key:
            c = np.full((H, W, 3), DARK, np.uint8)
            put(c, title, W / 2, 48 * k, 34 * k, INK, align="centre")
            paint(c)
            self._kept = key, c, _mask(W, H, r)
        _, c, m = self._kept
        x, y = (im.shape[1] - W) // 2, (im.shape[0] - H) // 2
        a, b = max(-x, 0), max(-y, 0)                        # a small or upright picture: what does not fit is cut off
        part = im[y + b:y + H - b, x + a:x + W - a]
        c, m = c[b:b + part.shape[0], a:a + part.shape[1]], m[b:b + part.shape[0], a:a + part.shape[1]]
        o = cv2.addWeighted(c, .94, part, .06, 0)
        for i in (slice(0, r), slice(-r, None)):             # the round corners
            for j in (slice(0, r), slice(-r, None)):
                q = m[i, j][..., None] / 255.0
                o[i, j] = o[i, j] * q + part[i, j] * (1 - q)
        part[:] = o

    def _stats(self, im, card, k, sides=("red", "blue")):
        """card: dict(title, rows=[(name, red, blue, text of red, text of blue), ...]). sides: each team is shown where it stands"""
        rows = card["rows"][:9]
        w, h = 1120, 150 + 58 * len(rows)
        self._whole(im, k, (tuple(map(tuple, rows)), sides), card["title"], w, h, lambda c: self._stats_on(c, rows, k, sides, w))

    def _stats_on(self, im, rows, k, sides, w, x=0, y=0):
        for c, xx, al in ((sides[0], x + 40 * k, "left"), (sides[1], x + (w - 40) * k, "right")):
            put(im, self.names.get(c) or c.capitalize(), xx, y + 98 * k, 26 * k, LIGHT[c], align=al)
        m, L = x + w * k / 2, 240 * k
        for i, (n, a, b, ta, tb_) in enumerate(rows if sides[0] == "red" else [(n, b, a, tb_, ta) for n, a, b, ta, tb_ in rows]):
            yy = y + (142 + 58 * i) * k
            put(im, n, m, yy, 20 * k, SOFT, False, "centre")
            put(im, ta, x + 40 * k, yy, 26 * k)
            put(im, tb_, x + (w - 40) * k, yy, 26 * k, align="right")
            top = max(a or 0, b or 0, 1e-9)
            for v, c, side in ((a, sides[0], -1), (b, sides[1], 1)):
                q = max((v or 0) / top * L, 3 * k)
                panel(im, m - 130 * k - q if side < 0 else m + 130 * k, yy - 6 * k, q, 12 * k, TEAM[c], r=6 * k)

    def _goals(self, im, card, k, sides=("red", "blue")):
        """Where the goals of both teams went in. card: dict(title, goals=[events]). sides: each team is shown where it stands"""
        G = card["goals"]
        self._whole(im, k, (tuple((e.get("t"), e["team"], e.get("section"), e.get("entry_cm")) for e in G), sides), card["title"], 1120, 470, lambda c: self._goals_on(c, G, k, sides))

    def _goals_on(self, im, goals, k, sides, x=0, y=0):
        for j, c in enumerate(sides):
            G = [e for e in goals if e["team"] == c]
            x0, gw, gh, y0 = x + (50 + j * 540) * k, 480 * k, 170 * k, y + 170 * k
            put(im, "%s: %d" % (self.names.get(c) or c.capitalize(), len(G)), x0, y + 122 * k, 28 * k, LIGHT[c])
            for i in range(5):
                n = sum(e.get("section") == i + 1 for e in G)
                panel(im, x0 + i * gw / 5 + 1, y0, gw / 5 - 2, gh, GREEN if n else PANEL, r=3 * k, see=.35 + .65 * min(n / 4, 1) if n else 1)
                put(im, n or "", x0 + (i + .5) * gw / 5, y0 + 56 * k, 44 * k, align="centre")
                put(im, ("near post", "", "centre", "", "far post")[i], x0 + (i + .5) * gw / 5, y0 + gh + 24 * k, 17 * k, SOFT, False, "centre")
            cv2.polylines(im, [np.array([(x0, y0 + gh), (x0, y0), (x0 + gw, y0), (x0 + gw, y0 + gh)]).astype(np.int32)], False, (255, 255, 255), max(2, round(5 * k)), cv2.LINE_AA)
            for e in G:
                if e.get("entry_cm") is not None:
                    cv2.circle(im, (int(x0 + gw * (.5 + e["entry_cm"] / 20)), int(y0 + gh - 18 * k)), round(12 * k), (110, 240, 255), -1, cv2.LINE_AA)


CARDS = dict(stats=Overlay._stats, goals=Overlay._goals)


def e_known(e):
    """When this was known. Live, a goal is sometimes certain only later."""
    return e.get("known", e["t"])
