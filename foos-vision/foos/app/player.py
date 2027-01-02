"""Plays a saved game like a live one: with graphics, slow motion, single clips."""
import threading, time
import cv2
from . import review
from .archive import Replay
from .engine import Channel, lines, packet
from .. import value
from .numbers import compare, worth
from .overlay import Overlay


class Player:
    def __init__(self, path, st):
        self.rep, self.st = Replay(path), st
        self.out, self.on, self.playing, self.rate, self.pos, self.clip, self.graphics = Channel(), True, False, 1.0, 0.0, None, True
        o = self.overlay = Overlay()
        o.look.update(st["look"], logo=False)
        o.names = {k: self.rep.about["names"].get(k) or st["names"].get(k) for k in ("red", "blue")}
        o.place, o.limit = st["place"], st["limit"]
        o.rods = [(r.team, r.name) for r in self.rep.table.rods]
        self.ev = [e for e in self.rep.events if e["kind"] in ("shot", "GOAL")]
        self.lock, self.fresh = threading.Lock(), True
        self.th = threading.Thread(target=self._loop, daemon=True)
        self.th.start()

    def _loop(self):
        last, shown = time.perf_counter(), None
        while self.on:
            time.sleep(1 / 60 if self.playing or self.fresh else 1 / 25)
            now = time.perf_counter()
            dt, last = now - last, now
            with self.lock:
                if self.playing:
                    self.pos += dt * self.rate
                    if self.clip and self.pos > self.clip[1]:
                        self.pos = self.clip[0]
                    if self.pos >= self.rep.end:
                        self.pos, self.playing = self.rep.end, False
                i, t = self.rep.at(self.pos), self.pos
                if (i == shown and not self.fresh) or not (self.out.wanted or self.fresh):
                    continue
                shown, self.fresh = i, False
            f = self.rep.frame(i)
            if f is None:
                continue
            u = float(self.rep.vt[i])
            m, h, w = self.rep.moment(u), f.shape[0], f.shape[1]
            if m and self.graphics:
                f = self.overlay.draw(f.copy(), self.rep.table, m, [e for e in self.ev if abs(e["t"] - u) < 13], self.rep.trail(u), hits=self.rep.hits(u))
            self.out.put((dict(packet(self.rep.table, m, w, h) if m else dict(size=[w, h]), t=round(u, 3), playing=self.playing, rate=self.rate, clip=self.clip), cv2.imencode(".jpg", f, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes()))

    def do(self, t=None, play=None, rate=None, clip=None, graphics=None, step=0, look=None):
        with self.lock:
            if clip is not None:
                self.clip = tuple(clip) if clip else None
                if clip:
                    self.pos, self.playing = float(clip[0]), True
            if t is not None:
                self.pos = min(max(float(t), 0), self.rep.end)
                if self.clip and not self.clip[0] - .1 <= self.pos <= self.clip[1] + .1:
                    self.clip = None
            if step:
                self.playing = False
                self.pos = float(self.rep.vt[min(max(self.rep.at(self.pos) + step, 0), len(self.rep.vt) - 1)]) + 1e-4
            if play is not None:
                self.playing = bool(play)
                if play and self.pos >= self.rep.end - .05:
                    self.pos = 0.0
            if rate is not None:
                self.rate = min(max(float(rate), .05), 8)
            if graphics is not None:
                self.graphics = bool(graphics)
            if look:
                self.overlay.look.update(look)
            self.fresh = True

    def data(self):
        """Everything the window needs once"""
        r, tb = self.rep, self.rep.table
        n, B = dict(r.stats, match=True), r.stats.get("balls")
        return dict(about=r.about, end=r.end, events=[dict(t=e["t"], kind=e["kind"], team=e.get("team"), rod=e.get("rod"), text=review.line(e, tb)) for e in r.events if e["kind"] in ("GOAL", "shot", "pass", "pass lost", "loose ball caught", "match started", "match over", "kick-off")],
                    notes=r.notes, summary=review.summary(r), earned=value.rate(value.back(B)) if B else None, worth=worth(B[-1].get("players", "doubles") if B else "doubles"), rods=r.stats["rods"], teams=r.stats["teams"], compare=compare(n), goals=r.stats["goals"], shots=[e for e in r.events if e["kind"] == "shot"],
                    lines=lines(tb, tb.cam.w, tb.cam.h), team=tb.team, sides=tb.sides(), report=r.report, file=r.about.get("file"), pauses=r.pauses, time=r.stats.get("time") or r.time)

    def close(self):
        self.on = False
        self.th.join(5)
        self.rep.close()
