"""Measures a saved game again: every picture of its video, in peace, with the program as it is today.

While a match is running the computer may be too slow for every picture, so up to four are skipped for every one that is
measured. Afterwards there is time. It is also the way to get newer figures into an old game. Your notes, the title and the
names stay, and the numbers of the first time are kept inside the file in the folder "before".

  measure(path, out)   does it, in this process. -> dict with what is different now
  Later                does it in a second process while no camera and no video is running, one game after the other
"""
import json, os, shutil, subprocess, sys, threading, time, zipfile
import cv2
import numpy as np
from ..source import SourceError, VideoFile
from . import archive, review, speed
from .engine import Engine
from .settings import Settings
from .tape import AT, PHASES, pack
from .video import ALONE

HERE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))


class Stopped(Exception):
    pass


class Pictures(VideoFile):
    """The video of a saved game, with the times that its pictures really had"""
    def __init__(self, path, times):
        super().__init__(path)
        self.times = times

    def read(self):
        if self.i >= len(self.times):
            return None
        r = super().read()
        return r and (float(self.times[self.i - 1]), r[1])


class Rows:
    """Stands in for the running tape: the same video, with new numbers"""
    def __init__(self, video, times, w, h):
        self.video, self.times, self.w, self.h, self.rows = video, times, w, h, []

    def settle(self, m):
        """Now it is known which match it is, also for the first minutes"""
        for r in self.rows:
            G = [g for g in m["games"] if g["t0"] - .5 <= r[0]]
            on = bool(G) and r[0] <= m["t1"] + 1.5
            if on or r[AT["phase"]][0] in (PHASES.index("match"), PHASES.index("maybe")):
                r[AT["phase"]] = (PHASES.index("match"), m["no"], G[-1]["no"], r[0] > G[-1]["t1"] + 1.5) if on else (PHASES.index("over" if G else "practice"), 0, 0, 0)

    def cut(self, t0, t1, out):
        os.replace(self.video, out)
        return dict(path=out, times=self.times, rows=np.array(self.rows))


class Again(Engine):
    """The engine without screen, window and tape: only look, track and understand"""
    def __init__(self, st, video, times, w, h, tell):
        self.rows, self.tell, self.last = Rows(video, times, w, h), tell, 0.0
        super().__init__(st, look_after=False)
        self._fresh(video, 0, 0, True)
        self.watch.write = lambda line: None
        self.src, self.live = Pictures(video, times), False

    def _tape(self, im):
        pass

    def keep(self, *a, **k):
        pass

    def _add(self, t, f, m):
        if m is not None:
            r = pack(m, m["v"])
            r[AT["frame"]] = int(np.searchsorted(self.rows.times, t - 1e-6))
            self.rows.rows.append(r)
        if time.time() - self.last > .5:                     # also a good moment to wait or to stop
            self.last = time.time()
            self.tell(t / max(self.rows.times[-1], .1))

    def run(self):
        if not self._find():
            raise RuntimeError(self.note)
        self._track()
        self.src.close()
        self.src.src.cap.release()                           # Windows moves no file that is still open
        self.se.finish()
        self.table = self.table.of(self.se.tr)


def the_match(se, a):
    """Which games were played? For each one either what was found now or what was found then: the one whose score fits the goals better.
    The first time knew more about the last one, because it saw what came after the match."""
    t0, t1 = a["play"]
    L = [m for m in se.matches if min(m["t1"], t1) - max(m["t0"], t0) > .5 * (t1 - t0)]
    goals = [e for e in se.log if e["kind"] == "GOAL" and e.get("counted") is not False]

    def wrong(g):
        if not g.get("score") or not g.get("done"):
            return 99
        return sum(abs(g["score"][c] - sum(e["team"] == c and g["t0"] - .5 <= e["t"] <= g["t1"] + 1.5 for e in goals)) for c in ("red", "blue"))
    G = []
    for old in a["games"]:
        new = next((g for m in L[:1] for g in m["games"] if min(g["t1"], old["t1"]) - max(g["t0"], old["t0"]) > .6 * (old["t1"] - old["t0"])), None)
        G.append(dict(new if new and wrong(new) <= wrong(old) and wrong(new) < 99 else old, no=old["no"]))
    return dict(no=1, t0=G[0]["t0"], t1=G[-1]["t1"], from_start=True, done=bool(a.get("complete")), won={c: sum(g["winner"] == c for g in G) for c in ("red", "blue")}, games=G)


def adopt(se, old, m):
    """Goals that were found the first time and not now, although the score says that there was one more. The first time knew what
    came after the match, and sometimes a hand or a shadow is simply in the way. They are taken over with everything that was known."""
    goals = lambda L: [e for e in L if e["kind"] == "GOAL" and e.get("counted") is not False]
    new = []
    for g in m["games"]:
        for c in ("red", "blue"):
            now = [e for e in goals(se.log) if e["team"] == c and g["t0"] - .5 <= e["t"] <= g["t1"] + 1.5]
            then = [e for e in goals(old) if e["team"] == c and g["t0"] - .5 <= e["t"] <= g["t1"] + 1.5 and not any(abs(e["t"] - q["t"]) < 4 for q in now)]
            for e in then[:max((g["score"] or {}).get(c, 0) - len(now), 0)]:
                new.append(dict(e, first_time=True))
                s = next((s for s in se.log if s["kind"] == "shot" and s["rod"] == e.get("rod") and abs(s["t"] - e["t"]) < 1.6), None)
                if s:
                    s["result"] = "goal"
                else:
                    new += [dict(s, first_time=True) for s in old if s["kind"] == "shot" and s.get("result") == "goal" and abs(s["t"] - e["t"]) < 1.6]
    se.log = sorted(se.log + new, key=lambda e: e["t"])
    return len([e for e in new if e["kind"] == "GOAL"])


def measure(path, out, st=None, tell=lambda part: None):
    """path: a saved game. out: the new file, in the same folder. tell(part) may raise Stopped"""
    st, d = Settings((st or Settings()).file), out + ".parts"
    st["save"] = False
    try:
        os.makedirs(d, exist_ok=True)
        with zipfile.ZipFile(path) as z:                     # not longer open than needed: meanwhile somebody may write a note in it
            a, notes = json.loads(z.read("about.json")), json.loads(z.read("notes.json"))
            times = np.load(z.open("track.npz"))["video_t"].astype(float)
            video = z.extract("video.mp4", d)
        old = archive.first_numbers(path)
        before = json.loads(old["about.json"])
        g = Again(st, video, times, a["width"], a["height"], tell)
        g.run()
        if len(g.rows.rows) < .9 * a["measured"]:
            raise RuntimeError("the video in it cannot be read to the end")
        se, end = g.se, float(times[-1])
        t0, t1 = a.get("play") or (0, end)
        m = the_match(se, a) if a["games"] else None
        if m:
            g.rows.settle(m)
            adopt(se, json.loads(old["events.json"]), m)
            t0, t1 = max(m["t0"] - 3, 0), min(m["t1"] + 5, end)
        new = sorted(review.everything(se, g.table, t0, t1, a["kind"], m) + [n for n in notes if n.get("mine")], key=lambda n: n["t"])
        more = {k: a[k] for k in ("created", "link", "file", "begins_at") if k in a}
        more.update(again=time.strftime("%Y-%m-%dT%H:%M:%S"), before=dict(measured=before["measured"], goals=before["goals"], games=[g["score"] for g in before["games"]], program=before.get("program")))
        archive.write(os.path.dirname(os.path.abspath(out)), g.rows, se, t0, t1, a["kind"], m, a["names"], a["source"], a["title"], new, a["complete"], more, out, old)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    b = archive.about(out)
    return dict(measured=[a["measured"], b["measured"]], pictures=b["pictures"], goals=[a["goals"], b["goals"]], games=[[g["score"] for g in q["games"]] for q in (a, b)])


def put(new, path):
    """The new file takes the place of the old one. Title, names or notes may have been changed meanwhile"""
    with zipfile.ZipFile(path) as x, zipfile.ZipFile(new) as y:
        a, b = (json.loads(z.read("about.json")) for z in (x, y))
        n, m = (json.loads(z.read("notes.json")) for z in (x, y))
    mine = lambda L: [q for q in L if q.get("mine")]
    more = {}
    if (a["title"], a["names"]) != (b["title"], b["names"]):
        more["about"] = dict(b, title=a["title"], names=a["names"])
    if mine(n) != mine(m):
        more["notes"] = sorted([q for q in m if not q.get("mine")] + mine(n), key=lambda q: q["t"])
    if more:
        archive.change(new, **more)
    for i in range(6):
        try:
            return os.replace(new, path)
        except PermissionError:                              # somebody is just looking at it, for example a virus scanner
            if i == 5:
                raise
            time.sleep(1)


def child(path, out):
    """Runs in the second process. The first one says go, wait or stop, and is told how far it is. If the first one ends, this one ends too"""
    speed.prepare(calm=True)
    go, stop = threading.Event(), threading.Event()
    go.set()
    say = lambda **k: print(json.dumps(k), flush=True)

    def listen():
        for line in sys.stdin:
            w = line.strip()
            go.set() if w == "go" else go.clear() if w == "wait" else None
            if w == "stop":
                break
        stop.set()
        go.set()
    threading.Thread(target=listen, daemon=True).start()

    def tell(part):
        say(part=round(part, 4))
        go.wait()
        if stop.is_set():
            raise Stopped()
    try:
        say(done=measure(path, out, tell=tell))
        return 0
    except Stopped:
        return 2
    except Exception as x:
        say(error=str(x) or type(x).__name__)
        return 1
    finally:
        speed.stop()


class Later:
    """The games that wait to be measured again"""
    def __init__(self, engine, put=put):
        self.g, self.put, self.todo, self.now, self.quit, self.last = engine, put, [], None, threading.Event(), None
        engine.after = self.add
        self.th = threading.Thread(target=self._loop, daemon=True)
        self.th.start()

    def add(self, path):
        """A game that was just saved, or that somebody chose"""
        if path not in self.todo and not (self.now and self.now["path"] == path):
            self.todo.append(path)

    def forget(self, path=None):
        """None: all of them, also the one that is being measured"""
        self.todo = [p for p in self.todo if path and p != path]
        if self.now and path in (None, self.now["path"]):
            self.now["stop"] = True

    def free(self):
        return not (self.g.state in ("opening", "searching", "running") and self.g.threads)

    def status(self):
        n = self.now
        if not n and not self.todo:
            return dict(file=None, waiting=[], last=self.last) if self.last else None
        left = None
        if n and n["part"] > .02 and n["busy"] > 5:
            left = round(n["busy"] / n["part"] * (1 - n["part"]))
        return dict(file=n and os.path.basename(n["path"]), part=n["part"] if n else 0, left=left, held=not self.free(), waiting=[os.path.basename(p) for p in self.todo], last=self.last)

    def _loop(self):
        for f in sorted(os.listdir(self.g.st["games"])) if os.path.isdir(self.g.st["games"]) else ():
            p = os.path.join(self.g.st["games"], f)
            try:
                if f.startswith(".again-") and time.time() - os.path.getmtime(p) > 6 * 3600:      # left after a power cut
                    shutil.rmtree(p, ignore_errors=True) if os.path.isdir(p) else os.remove(p)
                elif f.endswith(".foos") and self.g.st["every"] != "skip" and archive.about(p).get("wanted"):
                    self.add(p)                              # the program was ended before it was its turn
            except Exception:
                pass
        while not self.quit.wait(.5):
            if self.todo and self.free():
                p = self.todo.pop(0)
                if os.path.exists(p):
                    try:
                        self._one(p)
                    except Exception as x:
                        self.last = dict(file=os.path.basename(p), error=str(x))
                    self.now = None

    def _one(self, path):
        n = self.now = dict(path=path, part=0.0, busy=0.0, stop=False, answer=None)
        out = os.path.join(os.path.dirname(path), ".again-%d.foos" % (time.time() * 1000))
        me = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, "-u", os.path.join(HERE, "fooseye.py")]
        p = subprocess.Popen(me + ["games", "again", path, "--to", out], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8", **ALONE)

        def listen():
            for line in p.stdout:
                try:
                    q = json.loads(line)
                except ValueError:
                    continue
                n["part"] = q.get("part", n["part"])
                if "done" in q or "error" in q:
                    n["answer"] = q
        th = threading.Thread(target=listen, daemon=True)
        th.start()
        said, t, asked = "go", time.time(), None
        try:
            while p.poll() is None:
                time.sleep(.25)
                w = "stop" if n["stop"] or self.quit.is_set() else "go" if self.free() else "wait"
                n["busy"] += (time.time() - t) * (said == "go")
                t = time.time()
                if w != said:
                    said = w
                    try:
                        p.stdin.write(w + "\n")
                        p.stdin.flush()
                    except OSError:
                        pass
                    asked = time.time() if w == "stop" else None
                if asked and time.time() - asked > 1.5:      # it is still looking for the table
                    p.kill()
                    p.wait(10)
            th.join(5)
            a = n["answer"] or {}
            if "done" in a and not n["stop"]:
                self.put(out, path)
                self.last = dict(file=os.path.basename(path), **a["done"])
                self.g.say("Measured again: %s" % os.path.basename(path))
            elif not n["stop"] and not self.quit.is_set():
                self.last = dict(file=os.path.basename(path), error=a.get("error") or "it was stopped")
                self.g.say("This game could not be measured again: %s (%s)" % (os.path.basename(path), self.last["error"]))
        finally:
            if p.poll() is None:
                p.kill()
                p.wait(10)
            shutil.rmtree(out + ".parts", ignore_errors=True)
            for f in (out, out + ".tmp"):
                if os.path.exists(f):
                    os.remove(f)

    def close(self):
        self.quit.set()
        self.th.join(8)
