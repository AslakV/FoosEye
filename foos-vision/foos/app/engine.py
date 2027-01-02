"""Runs everything: reads the pictures, tracks, shows with a small delay, replays goals, keeps the games.

  worker    takes pictures from the source and tracks them. If the camera is faster, only the newest one is tracked, but all are kept.
  press     compresses every picture once (for the window and for replays) and puts it on the tape
  show      plays the pictures a second later at an even pace. By then shots are known, so the graphics are in time. A goal is
            certain only when the ball is served again, 4 to 6 s later: a video file is measured that far ahead (AHEAD)
  counting  statistics, once a second

Two pictures with graphics are made, each with its own switches and replays (Screen): "live" goes out, for OBS and the like, and
"analytics" is only for the window. A picture that nobody looks at is not drawn. "clean" has the numbers of every moment.
"""
import os, queue, threading, time, traceback
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np
from ..session import Session
from ..source import Ahead, SourceError, shrink
from ..table import CalibrationError
from . import archive, numbers, review, speed
from .inputs import open_source
from .overlay import HITS, Overlay
from .settings import HOME, Settings
from .tape import Tape, sweep
from .video import Writer, clean, codec
from .view import Table, between, moment, steady

ROOM = 700e6                                                 # bytes of uncompressed pictures that may wait to be shown
RING = 16.0                                                  # seconds of pictures in memory, for replays
AHEAD = 6.5                                                  # a video file is measured this many seconds before it is shown, so that every goal is known in time
LATE = 7.0                                                   # a goal that is known only after this many seconds gets no replay any more
MEMORY = 600.0                                               # seconds on the tape before it is known whether they belong to a match
EVENTS = ("shot", "GOAL", "pass", "pass lost", "kick-off", "loose ball caught", "ball lost", "break", "match started", "match over", "game over", "possession over 12 s", "table left")


class Channel:
    """The newest thing of one kind, for any number of listeners. Whoever is slow misses some, nobody waits for him."""
    def __init__(self):
        self.c, self.n, self.v, self.users, self.asked = threading.Condition(), 0, None, 0, 0.0

    def put(self, v):
        with self.c:
            self.n, self.v = self.n + 1, v
            self.c.notify_all()

    def get(self, seen=0, wait=2.0):
        """-> (number, thing) newer than the number seen, or None"""
        with self.c:
            if self.n <= seen or self.v is None:
                self.c.wait(wait)
            return (self.n, self.v) if self.n > seen and self.v is not None else None

    def clear(self):
        with self.c:
            self.v = None

    @property
    def wanted(self):
        return self.users > 0 or time.time() - self.asked < 3


class Screen:
    """One picture with graphics: its switches, its replay, its card, and who is looking at it"""
    def __init__(self, name):
        self.name, self.overlay, self.out = name, Overlay(), Channel()
        self.reset()

    def reset(self):
        self.scene, self.card, self.replayed = None, None, set()
        self.item = self.version = self.numbers = None       # what the last picture was made of

    def stop(self):
        """End of a replay: back to the game"""
        self.scene = self.item = None


class Item:
    __slots__ = ("t", "im", "m", "jpg", "size")

    def __init__(self, t, im, m=None):
        self.t, self.im, self.m, self.jpg, self.size = t, im, m, None, (im.shape[1], im.shape[0])


def packet(tb, m, w, h, extra=None):
    """What the window needs to draw on the clean picture: places as parts of its width and height, times 10000"""
    q = lambda P: [[int(round(10000 * x / w)), int(round(10000 * y / h))] for x, y in np.atleast_2d(P)]
    o = dict(t=round(m["t"], 3), size=[w, h])
    if tb is not None:
        r = tb.prof["ball_diameter"] / 2
        o.update(ball=q(tb.px(*m["ball"], r))[0] if m["ball"] else None, speed=round(3.6 * m["speed"], 1) if m["speed"] else None, pos=m["pos"], goalie=m["goalie"], ways=m.get("ways"),
                 hands=[int(v[2]) for v in m["rods"]], figures=[None if f is None else [q(f[0]), q(f[1])] for f in tb.figures(m)], score=m["score"], sets=m["sets"], phase=m["phase"])
        if m.get("way") and m["way"]["end"]:
            P = np.array(m["way"]["points"], float)
            o["way"] = dict(points=q(tb.cam.project(np.c_[P, np.full(len(P), r)])), end=m["way"]["end"])
    if extra:
        o.update(extra)
    return o


def lines(tb, w, h):
    """The rods in the picture, for pointing at them"""
    x = tb.prof["wall_width"] / 2
    q = lambda P: [[int(round(10000 * a / w)), int(round(10000 * b / h))] for a, b in P]
    return [dict(rod=r.i, name=r.name, team=r.team, line=q(tb.cam.project(np.array([(-x, r.y, r.z), (x, r.y, r.z)]))), field=q(tb.cam.project(np.array([(-x, r.y - .06, 0), (x, r.y - .06, 0), (x, r.y + .06, 0), (-x, r.y + .06, 0)]))))
            for r in tb.rods]


class Engine:
    def __init__(self, st=None, look_after=True):
        """look_after: also save what a crash has left"""
        self.st = st or Settings()
        self.after = lambda path: None                       # told every saved game that should be measured again, see again.py
        self.public, self.private = self.screens = Screen("live"), Screen("analytics")
        self.overlay, self.clean, self.program = self.public.overlay, Channel(), self.public.out
        self.state, self.note, self.name, self.live = "idle", "", "", False
        self.se = self.table = self.src = self.tape = None
        self.on, self.paused, self.fast = False, False, False
        self.lock, self.log = threading.RLock(), deque(maxlen=60)
        self.recorder, self.camera_out = None, None
        self.task = None                                     # practice: dict(kind="match" or "shooting", state, t0)
        self.saved = []                                      # games of this session
        self.numbers, self.player, self.speed, self.threads = {}, None, 0.0, []
        self.loading, self.swap = None, None                 # what is being loaded; the next video, while the last one is still being saved
        self.watch, self.rate, self.lead = speed.Watch(os.path.join(HOME, "speed.log")), 1.0, 1.5
        self.pos = self.at = self.clip = self.shown = None   # time and moment on the screen; the pictures of the last goal; the last picture
        self.delay, self.raw, self.ready, self.added, self.ring = self.st["delay"], 1e9, deque(), -9.0, deque()
        self.version, self.big, self.one = 0, None, threading.Lock()      # changes with every switch; the picture that both views draw on
        self.pool = ThreadPoolExecutor(1)
        self.apply()
        if look_after:
            threading.Thread(target=lambda: codec() and sweep(self.st["games"], self.say), daemon=True).start()

    def apply(self):
        """Settings that the drawing uses"""
        s = self.st
        for v, look in ((self.public, s["look"]), (self.private, s["look_analytics"])):
            o = v.overlay
            o.look.update(look)
            o.names, o.place, o.limit, o.title = s["names"], s["place"], s["limit"], s["title"]
        self.touch()

    def touch(self):
        """Something on the picture has changed: draw it again, also while the video is paused or when it is over"""
        self.version += 1
        i = self.shown
        if self.state == "ended" and i is not None and not any(t.is_alive() for t in self.threads if t.name == "_show"):
            for v in self.screens:
                if v.out.wanted:
                    self._draw(v, i)

    def say(self, s):
        self.note = s
        self.log.append((time.time(), s))

    def load(self, text, part=None, more=""):
        """Loading, for the window: what, how far (0 to 1, or None), and a few words"""
        self.loading = dict(text=text, part=part, more=more)
        self.note = text + ("" if part is None else " %.0f%%" % (100 * part)) + (", " + more if more else "")

    # ------------------------------------------------------------ start and stop
    def open(self, name, start=0, seconds=0, fast=False):
        """fast: work through a file as quickly as possible, without showing it at its own pace"""
        if self.threads:
            self.swap = str(name)
        try:
            self.close()
            for v in self.screens:                           # no picture of the last video while the next one is loading
                v.out.clear()
            self.clean.clear()
            self._begin(name, start, seconds, fast)
        finally:
            self.swap = None

    def _begin(self, name, start, seconds, fast):
        self._fresh(name, start, seconds, fast)
        self.threads = [threading.Thread(target=self._guard, args=(f,), daemon=True, name=f.__name__) for f in (self._worker, self._press, self._show, self._count)]
        for t in self.threads:
            t.start()

    def _fresh(self, name, start, seconds, fast):
        self.name, self.state, self.on, self.paused, self.fast, self.quit = str(name), "opening", True, False, fast, False
        self.first, self.long, self.title = start, seconds, ""
        self.load("Opening the video")
        self.items, self.ring, self.shown, self.rate = deque(), deque(), None, 1.0
        self.delay, self.raw, self.big, self.clip, self.at, self.ready = self.st["delay"], 1e9, None, None, None, deque()
        self.added = -9.0                                    # time of the newest picture for the screen
        self.in_press, self.trail, self.events, self.pos = queue.Queue(60), deque(maxlen=400), deque(maxlen=400), None
        self.se = self.table = self.src = self.tape = None
        self.kept, self.waiting, self.busy, self.numbers, self.early, self.closing = {}, [], [], {}, [], False
        more = dict(red=0, blue=0)
        for v in self.screens:
            v.reset()
            v.overlay.more = more                            # one score for both

    def _guard(self, f):
        try:
            f()
        except Exception as x:
            traceback.print_exc()
            self.fail("%s: %s" % (type(x).__name__, x))

    def fail(self, s):
        self.state, self.on = "error", False
        self.say(s)

    def close(self, wait=60):
        """Stop, and finish everything that is still open: a running match is saved as it is"""
        if not self.threads:
            return
        self.on, self.quit = False, True
        for t in self.threads:
            if t is not threading.current_thread():
                t.join(wait)
        self.record(False)
        self.virtual(False)
        self.threads = []
        if self.state not in ("error",):
            self.state = "idle"

    # ------------------------------------------------------------ worker
    def _worker(self):
        try:
            self.src, self.live, self.title = open_source(self.name, self.st, self.first, self.long, self.load, lambda title: setattr(self, "title", title))
        except SourceError as x:
            return self.fail(str(x))
        try:
            self._find() and self._track()
        finally:
            self._finish()

    def _find(self):
        """Look for the table. A live picture is shown meanwhile, so that the camera can be moved to a good place."""
        self.state = "searching"
        self.load("Looking for the table")
        # close looks at shots are done on the side, so that the picture does not stop. Only without a screen there is time to wait
        self.se, F = Session(live=not self.fast), [] if self.live else self.src.look_around(tell=lambda part: self.load("Looking through the video", part))
        while self.on:
            try:
                while self.live and len(F) < 36 and self.on:
                    t, f = self.src.read()[-1]
                    F.append(f)
                    self._add(t, shrink(f), None)
                    time.sleep(.22)
                if not self.on:
                    return False
                self.load("Finding the table in the picture")
                self.se.setup(F)
                break
            except CalibrationError as x:
                if not self.live:
                    self.fail("The table was not found in this video: %s" % x)
                    return False
                self.load("The table is not found yet", more="%s Both red rails and at least seven rods must be visible." % x)
                F = F[12:]
            except SourceError as x:
                self.fail(str(x))
                return False
        if not self.on:
            return False
        self._table()
        if not self.live:
            self.src = Ahead(self.src)
            h, w = shrink(F[0]).shape[:2]
            if not self.fast:
                self.delay = max(self.st["delay"], AHEAD)
            self.raw = ROOM / (w * h * 3 * self.src.fps)     # so many seconds of uncompressed pictures may wait, the others wait as jpg
            self.lead = float(np.clip(self.raw - 1, 2.5, 4.0))      # seconds that may be ready beyond that
        self.watch.begin(self.title or self.name, self.src, ", %d x %d, %s" % (*shrink(F[0]).shape[1::-1], "live" if self.live else "file"))
        self.loading = dict(text="Getting the first pictures ready", part=None, more="")
        self.state = "running"
        self.say("Table found")
        return True

    def _table(self):
        self.table = Table.of(self.se.tr)
        for v in self.screens:
            v.overlay.rods = [(r.team, r.name) for r in self.table.rods]

    def _tape(self, im):
        if self.st["save"] and codec():
            try:
                fps = self.src.fps
                self.tape = Tape(self.st["games"], im.shape[1], im.shape[0], fps, self.st["quality"], wait=not self.live)
            except (OSError, RuntimeError) as x:
                self.say("Games cannot be saved: %s" % x)
        elif self.st["save"]:
            self.say("Games cannot be saved without ffmpeg. Install it with: pip install imageio-ffmpeg")

    def _track(self):
        se, src, t_keep, t_check, recent, moved, count, t_feet = self.se, self.src, -9, 0, deque(maxlen=36), 0, deque(maxlen=60), 0
        watch, clock = self.watch, time.perf_counter
        checking = [None]
        while self.on:
            if self.paused and not self.live:
                time.sleep(.02)
                continue
            try:
                q = clock()
                r = src.read()
                watch.note("read", clock() - q)
            except SourceError as x:
                self.say(str(x))
                break
            if r is None:
                break
            if self.live:
                for t, f in r[:-1]:
                    f = se.extra(f, t)
                    if f is not None:
                        self._add(t, f, None)
                r = r[-1]
            elif not self.fast and self.st["every"] != "all" and self.pos is not None:
                # a file on a slow computer: like with a camera, some pictures are only recorded and used for the close look
                room = r[0] - self.pos - self.delay
                for _ in range(sum(room < v * self.lead for v in (.6, .4, .25, .1))):
                    q = clock()
                    f, r2 = se.extra(r[1], r[0]), src.read()
                    if f is not None:
                        self._add(r[0], f, None)
                    else:
                        self._still(r[0])
                    watch.note("extra", clock() - q)
                    if r2 is None:
                        break
                    r = r2
            t, f = r
            q = clock()
            s = se.step(f, t)
            watch.note("step", clock() - q)
            if not s.get("repeat"):
                f = s["frame"]
                if self.tape is None and self.st["save"] and not self.kept.get("tried"):
                    self.kept["tried"] = True
                    self._tape(f)
                m = moment(s)
                m["v"] = (s["ball"]["vx"], s["ball"]["vy"])
                if m["ball"]:
                    self.trail.append((t, *m["ball"]))
                self._add(t, f, m)
                count.append(time.perf_counter())
                self.speed = (len(count) - 1) / max(count[-1] - count[0], 1e-6)
            else:
                self._still(t)
            self._happened(s, t)
            # has the camera or the table been moved?
            if t - t_keep > .5 and not s.get("repeat"):
                recent.append(f)
                t_keep = t
            if checking[0] is not None and not checking[0].is_alive():
                moved, checking[0] = moved + 1 if checking[0].out else 0 if checking[0].out is False else moved, None
            if t - t_check > (10 if self.live or self.fast else 25) and checking[0] is None and not s.get("repeat"):
                t_check = t
                th = checking[0] = threading.Thread(target=lambda im: setattr(threading.current_thread(), "out", se.moved(im, find=speed.find_table)), args=(f.copy(),), daemon=True)
                th.out = None
                th.start()
            if (moved >= 2 or se.follow.lost or getattr(self, "again", False)) and len(recent) >= 12:
                self.say("The camera or table moved, finding it again")
                se.find_again(list(recent)[-12:])
                self._table()
                moved, self.again = 0, False
            if t - t_feet > 20:                              # the feet are known better after a while
                t_feet = t
                self._table()
            if not self.live and not self.fast:              # a file: do not run ahead of the screen
                while self.on and t - self._shown_to(t) > self.delay + self.lead and self.added > self._shown_to(t) + self.delay + .1:      # only while the screen has something to show
                    time.sleep(.005)
        if self.on:
            self.state = "ended"
            self.say("The video has ended" if not self.live else "The stream has ended")

    def _until(self, m, t):
        """Up to here a finished match is kept. If they kicked off once more after the last goal that was found, the winning goal
        was not seen: then until the counters were set back, so that it is in the video"""
        L = [e for e in list(self.se.log) if m["t1"] < e["t"] <= t]
        back = next((e["t"] for e in L if e["kind"] in ("game over", "set point", "new match")), None)
        if back and back - m["t1"] < 300 and any(e["kind"] == "kick-off" and (e.get("played") or e["t"]) < back - 3 for e in L):
            return back + 3
        return m["t1"] + 5

    def _shown_to(self, t):
        """Up to here a video file has been shown. Before the first picture: its beginning"""
        return self.pos if self.pos is not None else self.ring[0].t if self.ring else t

    def _still(self, t):
        """The picture of the video stands still: nothing to measure, but the time on the screen has to go on"""
        if t - self.added > .2 and self.se.last and "frame" in self.se.last:
            self._add(t, self.se.last["frame"], None)

    def _add(self, t, f, m):
        i, self.added = Item(t, f, m), t
        self.items.append(i)
        try:
            self.in_press.put(i, block=not self.live, timeout=20)
        except queue.Full:                                   # cannot follow: this picture is only tracked
            pass

    def _happened(self, s, t):
        """New events: for the graphics, for replays, for saving"""
        back = t - self.delay                                # what the screen shows right now
        if not self.live and not self.fast:
            back = min(back, self._shown_to(t))
        g = s.get("goal_now")
        if g:
            g["known"] = max(g["t"], back)
            self.early.append(g)
            self.events.append(g)
        for e in s["events"]:
            if e["kind"] == "GOAL":
                q = next((x for x in self.early if abs(x["t"] - e["t"]) < 3 and "done" not in x), None)
                if q:                                        # we said so already
                    q.update({k: v for k, v in e.items() if v is not None and k != "t"})
                    q["done"] = t
                    continue
            if e["kind"] in EVENTS:
                e["known"] = max(e["t"], back)
                self.events.append(e)
                if e["kind"] == "GOAL":                      # the counter goes up only now, but the screen is still before that
                    e["done"] = t
                    self.early.append(e)
            if e["kind"] == "match started":
                k = self.task
                if k and k["kind"] == "match" and k["state"] == "waiting" and e["t"] > k["t0"] - 90:
                    k.update(state="running", t0=e["t"], number=e["number"])
                self.say("Match %d has started" % e["number"])
            if e["kind"] == "match over":
                m = next((m for m in self.se.matches if m["no"] == e["number"]), None)
                if m:
                    self.keep(m["t0"] - 3, self._until(m, t), "match", m)
                    self.say("Match %d is over" % e["number"])
        # an early goal stays on the screen until the real one takes over. If the ball came back without a goal, it is taken away
        for x in self.early:
            if self.se.game.brk is None and "back" not in x:
                x["back"] = t
        self.early = [x for x in self.early if back < x.get("done", 1e12) and t - x["t"] < 60 and ("done" in x or t - x.get("back", t) < 9)]

    # ------------------------------------------------------------ keeping games
    def keep(self, t0, t1, kind, match=None, done=True, title=""):
        """Save this part of the recording as a game, as soon as it is on the tape"""
        if self.tape is None:
            return self.say("Nothing is being recorded, so nothing can be saved")
        k = self.task
        if match and k and k["kind"] == "match" and k["state"] == "running" and abs(k["t0"] - match["t0"]) < 200:
            kind, self.task = "practice", None
        self.waiting.append(dict(t0=t0, t1=t1, kind=kind, match=match and dict(match), done=done, title=title))

    def _save(self, w):
        se, k = self.se, w["match"]["no"] if w["match"] else None
        try:
            note = review.everything(se, self.table, w["t0"], w["t1"], w["kind"], w["match"])
            file = not self.live and "://" not in self.name
            more = dict(link=None if file or self.live and "://" not in self.name else self.name, file=os.path.basename(self.name) if file else None, begins=not self.live, wanted=self.st["every"] != "skip")
            new = archive.write(self.st["games"], self.tape, se, w["t0"], w["t1"], w["kind"], w["match"], dict(self.st["names"]), getattr(self, "title", self.name), w["title"], note, w["done"], more)
            if new:
                old = self.kept.get(k) if k else None
                if old and old != new and os.path.exists(old):       # the same match, now with its real end
                    os.remove(old)
                if k:
                    self.kept[k] = new
                self.saved.append(dict(file=os.path.basename(new), kind=w["kind"], at=time.time()))
                self.say("Saved: %s" % os.path.basename(new))
                if archive.about(new)["wanted"]:
                    self.after(new)
        except Exception as x:
            traceback.print_exc()
            self.say("The game could not be saved: %s" % x)
        finally:
            self.busy.remove(w)

    def _look_after_tape(self, now, last=False):
        if self.tape is None:
            return
        if self.tape.error and not self.kept.get("told"):
            self.kept["told"] = True
            self.say("The video could not be written: %s" % self.tape.error)
        for w in [w for w in self.waiting if last or self.tape.ready(w["t1"])]:
            self.busy.append(w)
            self.waiting.remove(w)
            if last:
                self._save(w)
            else:
                threading.Thread(target=self._save, args=(w,), daemon=True).start()
        while last and self.busy:                            # one may still be at work
            time.sleep(.05)
        need = [now - MEMORY] + [w["t0"] for w in self.waiting + self.busy] + ([self.task["t0"]] if self.task and self.task["state"] == "running" else [])
        need += [m["t0"] for m in self.se.matches[-1:] if m["no"] not in self.kept]
        self.tape.forget(min(need) - 10)

    def _finish(self):
        """The end of the source: close looks, last match, tape"""
        self.closing = True
        if self.src is not None and hasattr(self.src, "close"):
            self.src.close()
        if self.se is not None and self.se.tr is not None and self.se.last:
            for e in self.se.finish():
                if e["kind"] in EVENTS:
                    self.events.append(e)
            self.in_press.put(None)
            self.press_done = threading.Event()
            if threading.current_thread().name == "_worker":
                next(t for t in self.threads if t.name == "_press").join(60)
            if self.tape:
                self.tape.close()
                k, t = self.task, self.se.last["t"]
                for m in self.se.matches:
                    if m["no"] not in self.kept and not any(w["match"] and w["match"]["no"] == m["no"] for w in self.waiting) and (m["t1"] - m["t0"] > 45 or len(m["games"]) > 1):
                        self.keep(m["t0"] - 3, self._until(m, t) if m["done"] else t, "match", m, m["done"])
                if self.task and self.task["state"] == "running":
                    self.keep(k["t0"], t, "practice" if k["kind"] == "match" else "shooting", None, k["kind"] == "shooting")
                self.task = None
                self._look_after_tape(t, True)
                self.tape.remove()
                self.tape = None
            self.recount(True)
        else:
            self.in_press.put(None)

    # ------------------------------------------------------------ press
    def _press(self):
        while True:
            try:
                i = self.in_press.get(timeout=1)
            except queue.Empty:
                if not self.on and self.closing:
                    return
                continue
            if i is None:
                return
            q = time.perf_counter()
            if self.tape is not None and self.table is not None:
                self.tape.put(i.im, i.t, i.m, i.m["v"] if i.m else (0, 0))
            q2 = time.perf_counter()
            i.jpg = cv2.imencode(".jpg", i.im, [cv2.IMWRITE_JPEG_QUALITY, 86])[1].tobytes()
            self.watch.note("tape", q2 - q)
            self.watch.note("jpeg", time.perf_counter() - q2)
            self.ring.append(i)
            if i.t > (self.ring[0].t if self.pos is None else self.pos) + self.raw:
                i.im = None                                  # it is shown later: compressed it needs a tenth of the memory
            while self.ring and self.ring[0].t < i.t - RING - (self.delay if not self.live else 0):
                self.ring.popleft()

    # ------------------------------------------------------------ show
    def _show(self):
        st, last, n = self.st, time.perf_counter(), 0
        due, done, begun, told = last, None, None, last
        while not self.quit:
            due = max(due + 1 / max(st["fps"], 5), time.perf_counter() - .1)
            time.sleep(max(0, due - time.perf_counter()))
            now = time.perf_counter()
            dt, last = now - last, now
            newest = self.ring[-1].t if self.ring else None
            if newest is None:
                if self.state in ("error", "ended"):
                    break
                continue
            end = newest - (0 if self.state == "ended" else self.delay if self.table is not None else .15)
            if now - told > 10 and self.state == "running":
                told = now
                self.watch.tell("behind the video: %.1f s ready, speed %.2f, %s%s" % (end - (self.pos or end), self.rate, "+".join(v.name for v in self.screens if v.out.wanted) or "no picture", ", paused" if self.paused else ""))
            if self.pos is None:
                if not self.live and not self.fast:          # first have some pictures ready
                    begun = begun or now
                    have, need = newest - self.ring[0].t, self.delay + .3 * self.lead
                    if have < need and now - begun < 30 and self.state == "running":
                        self.loading = dict(text="Getting the first pictures ready", part=have / need, more="")
                        continue
                self.pos = max(end, self.ring[0].t) if self.live or self.fast else self.ring[0].t
            elif self.fast or self.live and abs(end - self.pos) > 1.2:
                self.pos = end
            elif self.live:                                  # keep the distance by playing a little faster or slower, which nobody sees
                self.pos += dt * (1 + float(np.clip((end - self.pos) * .5, -.06, .06)))
            elif not self.paused:                            # a slow computer plays evenly a little slower, instead of stopping again and again
                want = 1.0 if self.state == "ended" else float(np.clip((end - self.pos) / (.3 * self.lead), .25, 1))
                self.rate += (want - self.rate) * min(dt / .6, 1)
                self.pos = min(self.pos + dt * self.rate, max(end, self.pos))
            if self.state in ("ended", "error") and self.pos >= newest - .02 and not any(v.scene for v in self.screens) and self.closing:
                n += 1
                if n > 30:
                    break
            self._drop()
            item = self._pick(self.pos)
            if item is None:
                continue
            fresh = item is not done
            if fresh:
                done = self.shown = item
                m, tb = self._moment(item), self.table
                self.at = m or self.at
                self._keep_goal()
                while self.ready and self.ready[0][0] <= self.pos + .05:      # statistics do not know more than the picture shows
                    self.numbers = self.ready.popleft()[1]
                if self.clean.wanted:
                    self.clean.put((packet(tb, m, *item.size) if m else dict(t=item.t, size=list(item.size)), item.jpg))
            jobs = []
            for v in self.screens:
                sc, out = v.scene, v is self.public and (self.recorder or self.camera_out)
                if sc and now > sc["began"] + (sc["t1"] - sc["t0"]) / sc["rate"] + .5:
                    v.stop()                                 # it ran out while nobody was looking
                if (v.out.wanted or out) and (v.item is not item or v.scene or v.version != self.version or v.numbers is not self.numbers and self._card(v, self.at) or out and self.recorder):
                    jobs.append(v)
                elif not (v.out.wanted or out):
                    self._director(v, now=self.pos)          # goals that nobody sees are not shown later
            q = time.perf_counter()
            if len(jobs) == 2:                               # both at the same time
                f = self.pool.submit(self._draw, jobs[1], item, now)
                self._draw(jobs[0], item, now)
                f.result()
            elif jobs:
                self._draw(jobs[0], item, now)
            if jobs:
                self.watch.note("draw", time.perf_counter() - q)
            if self.paused or not any(v.out.wanted for v in self.screens):
                self.watch.last = None                       # nobody is looking: that is no freeze
            elif fresh:
                self.watch.shown()
        if self.ready:
            self.numbers = self.ready.pop()[1]
            self.ready.clear()

    def _drop(self):
        """Uncompressed pictures are big: keep only those that are still to come"""
        while self.items and self.items[0].t < self.pos - .2:
            i = self.items.popleft()
            if i is not self.shown:
                i.im = None

    def _pick(self, t):
        L = list(self.ring)                                  # a copy: another thread adds to it
        return next((i for i in reversed(L) if i.t <= t + 1e-6), L[0] if L else None)

    def _moment(self, item, among=None):
        L, m = [i for i in list(among if among is not None else self.ring) if i.m], item.m
        if m is None:
            a = next((i.m for i in reversed(L) if i.t < item.t), None)
            b = next((i.m for i in L if i.t > item.t), None)
            m = between(a, b, item.t) if a or b else None
        return steady(m, [i.m for i in L if -.4 < i.t - item.t < .3])

    def _full(self, item):
        """The picture in the size that goes out, as a copy to draw on"""
        h = self.st["height"]
        with self.one:                                       # both views mostly need the same one
            if self.big is None or self.big[0] is not item or self.big[1].shape[0] != h:
                raw = item.im
                im = raw if raw is not None else cv2.imdecode(np.frombuffer(item.jpg, np.uint8), 1)
                if im.shape[0] != h:
                    im = cv2.resize(im, (int(round(im.shape[1] * h / im.shape[0] / 2)) * 2, h), interpolation=cv2.INTER_LINEAR if im.shape[0] < h else cv2.INTER_AREA)
                self.big = item, im
            return self.big[1].copy()

    def _draw(self, v, item, clock=None):
        """One of the two pictures with graphics"""
        o, tb, now, m, clock = v.overlay, self.table, self.pos, None, clock or time.perf_counter()
        v.item, v.version, v.numbers = item, self.version, self.numbers
        E = [e for e in list(self.events) if e["kind"] in ("shot", "GOAL")]
        H = [e for e in list(self.events)[-30:] if e.get("speed_kmh") and e["kind"] in HITS]
        self._director(v, E, now, clock)
        sc = v.scene
        if sc:                                               # a replay is running
            t = sc["t0"] + (clock - sc["began"]) * sc["rate"]
            if t >= sc["t1"]:
                v.scene = sc = None
            else:
                i = next((i for i in reversed(sc["items"]) if i.t <= t), sc["items"][0])
                im, m = self._full(i), self._moment(i, sc["items"])
                if m:
                    o.draw(im, tb, m, [e for e in E if sc["t0"] - 1 < e["t"] <= t], sc["trail"], replay=sc["rate"], goal=sc["event"], hits=H)
        if not sc:
            im, m = self._full(item), self._moment(item)
            if m and tb is not None:
                extra = [e for e in list(self.early) if e["t"] <= now < e.get("done", 1e12)]
                o.draw(im, tb, m, E, list(self.trail), card=self._card(v, m), extra=extra, hits=H)
        if v is self.private:                                # the window marks rods on it, so it needs the numbers too
            h, w = im.shape[:2]
            return v.out.put((dict(packet(tb, m, w, h) if m and tb is not None else dict(size=[w, h]), t=round(now, 3), replay=bool(sc)), cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tobytes()))
        if self.recorder:
            self.recorder.put(im)
        if self.camera_out:
            c = self.camera_out
            c.send(im if im.shape[1] == c.width and im.shape[0] == c.height else cv2.resize(im, (c.width, c.height)))
        if self.program.wanted:
            self.program.put((dict(t=round(now, 3), replay=bool(sc)), cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tobytes()))

    def _director(self, v, E=None, now=0.0, clock=None):
        """After a goal: first the banner, then the replay, by itself. It is over when the ball is played again. In a video file that
        moment is known, so the replay is made to fit. Live it is not: then the replay goes straight to the shot, so that the goal
        is always seen, and back to the game."""
        sc = v.scene
        if sc:
            if sc["auto"] and not v.overlay.look["replay"]:  # switched off while it was running
                return v.stop()
            if sc["auto"] and self.live and not sc.get("short") and (self._play_on(sc["goal"]) or 1e12) <= now:
                clock = clock or time.perf_counter()
                sc["short"], sc["t1"] = True, min(sc["t1"], sc["goal"] + .4)
                sc["began"] = min(sc["began"], clock - (sc["goal"] - .7 - sc["t0"]) / sc["rate"])
            return
        for e in (E if E is not None else [e for e in list(self.events) if e["kind"] == "GOAL"])[-6:]:
            if e["kind"] != "GOAL" or e["t"] in v.replayed:
                continue
            start = max(e["t"] + 2, e["known"] + .3)
            if now >= start:
                v.replayed.add(e["t"])                       # also if it is not shown: an old goal does not come back when the switch is turned on
                if E is not None and v.overlay.look["replay"] and e["known"] - e["t"] < LATE and now < start + 1.5:
                    self.replay(e, v=v, auto=True, clock=clock)

    def _play_on(self, t):
        """When was the ball played again after this goal? The ball lies on the table some seconds before that. None: not yet known"""
        return next((e.get("played") or e["t"] for e in list(self.events)[-12:] if e["kind"] == "kick-off" and (e.get("played") or e["t"]) > t + 1), None)

    def _keep_goal(self):
        """The pictures of the last goal are kept, so that it can be shown again at any time"""
        r = self.st["replay"]
        e = next((e for e in reversed(list(self.events)) if e["kind"] == "GOAL" and e["t"] + r["after"] <= self.pos), None)
        if e is not None and (self.clip is None or self.clip["event"] is not e):
            a, b = e["t"] - r["before"], e["t"] + r["after"]
            self.clip = dict(event=e, items=[i for i in list(self.ring) if a - .1 <= i.t <= b], trail=[q for q in list(self.trail) if a - 1 < q[0] <= b])

    def replay(self, e=None, seconds=8, v=None, auto=False, clock=None):
        """Show a shot again in slow motion, or simply the last seconds. auto: by itself after a goal"""
        r, v = self.st["replay"], v or self.public
        a, b = (e["t"] - r["before"], e["t"] + r["after"]) if e else (self.pos - seconds, self.pos)
        items, trail = [i for i in list(self.ring) if a - .1 <= i.t <= b], [q for q in list(self.trail) if a - 1 < q[0] <= b]
        c = self.clip
        if e and c and c["event"] is e and len(c["items"]) > len(items):       # longer ago than the pictures in memory
            items, trail = c["items"], c["trail"]
        if len(items) < 5:
            return None if auto else self.say("There is nothing to replay yet")
        rate, a = r["rate"] if e else max(r["rate"], .5), max(a, items[0].t)
        play = self._play_on(e["t"]) if auto and not self.live else None
        if play:                                             # as long as there is time, but always from a second before the goal
            a = max(a, min(b - (play + .3 - self.pos) * rate, e["t"] - 1.0))
        v.scene = dict(t0=a, t1=b, rate=rate, began=clock or time.perf_counter(), items=items, goal=e["t"] if e else None, event=e if e and e["kind"] == "GOAL" else None, trail=trail, auto=auto)

    def last_goal(self):
        t = self.pos or 0
        return next((e for e in reversed(list(self.events)) if e["kind"] in ("GOAL", "shot") and e["t"] <= t and (e["kind"] == "GOAL" or e["t"] > t - 8)), None)

    def _card(self, v, m):
        k = v.card or ("stats" if self.st["breaks" if v is self.public else "breaks_analytics"] and m and m["phase"]["pause"] else None)
        if k == "stats":
            return numbers.card(self.numbers)
        if k == "goals":
            return dict(kind="goals", title="Goals of this match" if self.numbers.get("match") else "Goals", goals=self.numbers.get("goals", []))

    # ------------------------------------------------------------ counting
    def _count(self):
        t = 0
        while self.on:
            time.sleep(.25)
            if self.state == "running" and time.time() - t > 1:
                self.recount()
                t = time.time()

    def recount(self, all_=False, now=False):
        """now: show it at once, and not only when the screen is there"""
        try:
            if self.se and self.se.game and self.se.last:
                new = numbers.count(self.se, self.table, getattr(self, "scope", "match"))
                if now or self.live or self.fast or not any(t.is_alive() for t in self.threads if t.name == "_show"):
                    self.numbers = new
                    self.ready.clear()
                else:
                    self.ready.append((self.se.last["t"], new))
        except (RuntimeError, IndexError, KeyError):         # the lists changed while they were read: next time
            if all_:
                traceback.print_exc()
        if not all_ and self.tape is not None and self.se and self.se.last:
            self._look_after_tape(self.se.last["t"])

    # ------------------------------------------------------------ outputs
    def record(self, on, path=None):
        """The picture with graphics as a video file"""
        if on and not self.recorder:
            if not codec():
                return self.say("Recording needs ffmpeg. Install it with: pip install imageio-ffmpeg")
            w, h = self._size()
            os.makedirs(self.st["games"], exist_ok=True)
            path = path or os.path.join(self.st["games"], "output_%s.mp4" % time.strftime("%Y-%m-%d_%H%M%S"))
            self.recorder = Writer(path, w, h, self.st["fps"], 2, out=("-movflags", "+frag_keyframe+empty_moov"))
            self.recorder.began = time.time()
            self.say("Recording the picture with graphics to %s" % os.path.basename(path))
        elif not on and self.recorder:
            r, self.recorder = self.recorder, None
            self.say("Recording finished: %s" % r.path if r.close() else "The recording failed: %s" % r.error)

    def virtual(self, on):
        """A camera that OBS, Teams or Zoom can choose"""
        if on and not self.camera_out:
            try:
                import pyvirtualcam
                w, h = self._size()
                self.camera_out = pyvirtualcam.Camera(width=w, height=h, fps=self.st["fps"], fmt=pyvirtualcam.PixelFormat.BGR)
                self.say("Virtual camera is on: %s" % self.camera_out.device)
            except ImportError:
                self.say("The virtual camera needs one more package. Install it with: pip install -r requirements-extra.txt")
            except Exception as x:
                self.say("The virtual camera could not be started. Is OBS installed? (%s)" % str(x)[:160])
        elif not on and self.camera_out:
            c, self.camera_out = self.camera_out, None
            c.close()
            self.say("Virtual camera is off")

    def _size(self):
        a = self.ring[-1].size[0] / self.ring[-1].size[1] if self.threads and self.ring else 16 / 9
        return int(round(a * self.st["height"] / 2)) * 2, self.st["height"]

    # ------------------------------------------------------------ practice
    def practice(self, kind):
        """match: the next match (or the one that is running) is kept and can be reviewed. shooting: from now on until stop."""
        if self.state != "running":
            return self.say("Choose a camera or video first")
        t = self.se.last["t"]
        ph = self.se.phase
        self.task = dict(kind=kind, state="running" if kind == "shooting" else "waiting", t0=t, number=None, clock=time.time())
        if kind == "match" and ph["kind"] == "match" and self.se.matches and len(self.se.matches[-1]["games"]) == 1 and sum(self.se.match.score().values()) <= 1:
            m = self.se.matches[-1]                          # it has only just begun
            self.task.update(state="running", t0=m["t0"], number=m["no"])
        self.say("Shooting practice is running" if kind == "shooting" else "Waiting for the next match")

    def practice_now(self):
        """Do not wait for the kick-off: it counts from here"""
        if self.task and self.task["state"] == "waiting":
            self.task.update(state="running", t0=self.se.last["t"] - 5)

    def practice_stop(self):
        k, self.task = self.task, None
        if k and k["state"] == "running":
            t = self.se.last["t"]
            m = next((m for m in self.se.matches if m["no"] == k["number"]), None) if k["number"] else None
            self.task = dict(k) if m else None
            self.keep(k["t0"] - (3 if k["kind"] == "match" else 0), t, "practice" if k["kind"] == "match" else "shooting", m, k["kind"] == "shooting")
            self.task = None

    def keep_last(self, minutes):
        """Save what has just been played"""
        t = self.se.last["t"]
        self.keep(t - 60 * minutes, t, "clip")

    # ------------------------------------------------------------ for the window
    def status(self):
        s, tb = self.st, self.table
        f = (self.at or {}).get("phase") or self.se.phase if self.se and self.se.game else None
        k = self.task
        at, seen, now = self.at if self.threads else None, 1e12 if self.pos is None or self.live or not self.threads else self.pos + .1, self.pos or 0
        score = at and {c: at["score"][c] + sum(e["team"] == c and e["t"] <= now < e.get("done", 1e12) for e in list(self.early)) for c in ("red", "blue")}
        rec = [dict(t=e["t"], kind=e["kind"], text=review.line(e, tb), team=e.get("team"), rod=e.get("rod"), early=bool(e.get("early") and not e.get("done"))) for e in sorted(list(self.events)[-40:], key=lambda e: e["t"]) if not (e["kind"] == "shot" and e.get("result") == "goal") and e.get("known", 0) <= seen] if self.threads and tb else []
        if self.swap:                                        # the last video is still being finished
            return dict(state="opening", note="Finishing the last video", source=self.swap, title="", live=False, paused=False, pos=None, speed=0, camera=None, phase=None, more=self.overlay.more, score=None, sets=None, lines=None,
                        team=None, sides=None, loading=dict(text="Finishing the last video", part=None, more="A match that is running is saved first"), recording=None, virtual=None, card=None, replay=False,
                        keeping=False, lost=0, saving=len(getattr(self, "waiting", [])) + len(getattr(self, "busy", [])), practice=None, saved=self.saved[-5:], events=[], names=s["names"])
        busy = self.state in ("opening", "searching") or self.state == "running" and self.pos is None
        return dict(loading=self.loading if busy else None, sides=tb.sides() if tb else None, state=self.state, note=self.note, source=self.name, title=getattr(self, "title", ""), live=self.live, paused=self.paused, pos=self.pos if self.threads else None,
                    speed=round(self.speed, 1), rate=round(self.rate, 2) if self.threads and not self.live and self.state == "running" else 1, camera=round(self.src.fps, 1) if self.src and self.threads else None, phase=f, more=self.overlay.more,
                    score=score or self.se.match.score() if f else None, sets=(at["sets"] if at else self.se.match.sets()) if f else None,
                    lines=lines(tb, tb.cam.w, tb.cam.h) if tb else None, team=tb.team if tb else None,
                    recording=dict(file=os.path.basename(self.recorder.path), seconds=round(time.time() - self.recorder.began), error=self.recorder.error) if self.recorder else None,
                    virtual=self.camera_out.device if self.camera_out else None, card=self.public.card, replay=bool(self.public.scene) if self.threads else False,
                    keeping=self.tape is not None, lost=self.tape.lost if self.tape else 0, saving=len(getattr(self, "waiting", [])) + len(getattr(self, "busy", [])),
                    practice=dict(kind=k["kind"], state=k["state"], seconds=round(self.se.last["t"] - k["t0"]) if self.se and self.se.last else 0) if k else None,
                    saved=self.saved[-5:], events=rec[::-1], names=s["names"])
