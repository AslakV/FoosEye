"""The running recording. Whether a match has begun is often clear only at the first goal, so everything is recorded
all the time in pieces of four seconds. Pieces that nobody needs are thrown away, and a game is cut out of the rest."""
import os, shutil, time
import numpy as np
from .video import Writer, join

PIECE = 4                                                    # seconds
PHASES = ("practice", "maybe", "match", "over")
# one line of numbers for every measured picture
FIELDS = [("t", 1), ("frame", 1), ("seen", 1), ("ball", 2), ("speed", 1), ("last", 2), ("reach", 1), ("slide", 8), ("angle", 8), ("hand", 8), ("conf", 8),
          ("has", 3), ("score", 2), ("sets", 2), ("phase", 4), ("goalie", 1), ("known", 1), ("open", 5), ("soon", 5), ("velocity", 2), ("open_chip", 2), ("soon_chip", 2),      # until 28 December "open_diagonal" and "soon_diagonal", for another shot
          ("ways", 1), ("ways_side", 1), ("ways_known", 1), ("ways_open", 3), ("ways_soon", 3)]      # since 28 December: the 5-rods
SIZE = sum(n for _, n in FIELDS)
AT, _i = {}, 0
for _k, _n in FIELDS:
    AT[_k] = slice(_i, _i + _n)
    _i += _n


def pack(m, v=(0, 0)):
    """One moment (see view.moment) as numbers"""
    o = np.full(SIZE, np.nan)

    def put(k, x):
        o[AT[k]] = x
    put("t", m["t"])
    put("seen", m["ball"] is not None)
    put("ball", m["ball"] or (np.nan, np.nan))
    put("speed", np.nan if m["speed"] is None else m["speed"])
    put("last", m["last"] or (np.nan, np.nan))
    put("reach", m["reach"])
    for i, k in enumerate(("slide", "angle", "hand", "conf")):
        put(k, [np.nan if r[i] is None else float(r[i]) for r in m["rods"]])
    put("has", m["pos"] or (-1, 0, 0))
    put("score", (m["score"]["red"], m["score"]["blue"]))
    put("sets", (m["sets"]["red"], m["sets"]["blue"]))
    p = m["phase"]
    put("phase", (PHASES.index(p["kind"]), p["match"] or 0, p["game"] or 0, p["pause"]))
    g = m["goalie"]
    put("goalie", g["rod"] if g else -1)
    if g:
        put("known", g["known"])
        put("open", g["now"])
        if g["soon"]:
            put("soon", g["soon"])
        for k, n in (("open_chip", "now"), ("soon_chip", "soon")):
            if g.get("diagonal") and g["diagonal"][n]:
                put(k, g["diagonal"][n])
    w = m.get("ways")
    put("ways", w["rod"] if w else -1)
    if w:
        put("ways_side", w["side"])
        put("ways_known", w["known"])
        put("ways_open", w["now"])
        if w["soon"]:
            put("ways_soon", w["soon"])
    put("velocity", v)
    return o


def unpack(o, path=None):
    """The other way. path: Game.path, to work out where the ball was going"""
    g = lambda k: o[AT[k]]
    n = lambda v: None if np.isnan(v) else float(v)
    several = lambda k: None if np.isnan(g(k)[0]) else g(k).tolist()
    seen = g("seen")[0] > 0
    b, v, h, ph = g("ball"), g("velocity"), g("has"), g("phase")
    way = None
    if path and seen and (n(g("speed")[0]) or 0) >= .5:
        P, end, _ = path(b[0], b[1], v[0], v[1])
        way = dict(points=[tuple(map(float, q)) for q in P], end=end, meets=None) if len(P) > 1 else None
    return dict(t=float(o[0]), ball=(float(b[0]), float(b[1])) if seen else None, speed=n(g("speed")[0]) if seen else None, missing=0.0,
                last=None if np.isnan(g("last")[0]) else [float(x) for x in g("last")],
                rods=[(n(s), n(a), bool(q > 0), n(c)) for s, a, q, c in zip(g("slide"), g("angle"), g("hand"), g("conf"))], reach=bool(g("reach")[0] > 0),
                pos=(int(h[0]), float(h[1]), bool(h[2])) if h[0] >= 0 else None, way=way,
                goalie=dict(rod=int(g("goalie")[0]), now=g("open").tolist(), soon=several("soon"), known=int(g("known")[0]),
                            diagonal=dict(now=several("open_chip"), soon=several("soon_chip")) if several("open_chip") else None) if g("goalie")[0] >= 0 else None,
                ways=dict(rod=int(g("ways")[0]), side=int(g("ways_side")[0]), now=several("ways_open"), soon=several("ways_soon"), known=int(g("ways_known")[0])) if g("ways")[0] >= 0 else None,
                score=dict(red=int(g("score")[0]), blue=int(g("score")[1])), sets=dict(red=int(g("sets")[0]), blue=int(g("sets")[1])),
                phase=dict(kind=PHASES[int(ph[0])], match=int(ph[1]) or None, game=int(ph[2]) or None, pause=bool(ph[3])))


class Tape:
    def __init__(self, folder, w, h, fps, q=1, wait=False):
        self.dir = os.path.join(folder, ".tape-%d-%d" % (os.getpid(), time.time() * 1000 % 1e9))
        os.makedirs(self.dir, exist_ok=True)
        self.w, self.h, self.fps, self.size = w // 2 * 2, h // 2 * 2, max(5, int(round(fps))), 0
        self.size = self.fps * PIECE
        self.vt, self.rows, self.first, self.lost = [], [], 0, 0           # time of every picture on the tape; numbers; first piece kept
        self.on = Writer(os.path.join(self.dir, "%06d.ts"), w, h, self.fps, q, wait=wait,
                         out=("-f", "segment", "-segment_time", str(PIECE), "-segment_format", "mpegts", "-reset_timestamps", "1"))

    @property
    def error(self):
        return self.on.error

    def put(self, frame, t, m=None, v=(0, 0)):
        if self.on.put(frame):
            self.vt.append(t)
        else:
            self.lost += 1
        if m is not None:
            r = pack(m, v)
            r[AT["frame"]] = max(len(self.vt) - 1, 0)
            self.rows.append(r)

    def piece(self, k):
        return os.path.join(self.dir, "%06d.ts" % k)

    def _at(self, t):
        return int(np.searchsorted(self.vt, t))

    def ready(self, t1):
        """Is everything up to t1 safely in finished pieces?"""
        k = min(self._at(t1), len(self.vt) - 1) // self.size
        return os.path.exists(self.piece(k + 1))

    def forget(self, before):
        """Throw away pieces that end before this time"""
        while (self.first + 1) * self.size < len(self.vt) and self.vt[(self.first + 1) * self.size - 1] < before:
            try:
                os.remove(self.piece(self.first))
            except OSError:
                pass
            self.first += 1

    def cut(self, t0, t1, out):
        """Video and numbers from t0 to t1. -> dict(path, times of the pictures, rows). The video starts at the piece before t0."""
        if not self.vt:
            return None
        a, b = max(self._at(t0) // self.size, self.first), min(self._at(t1), len(self.vt) - 1) // self.size
        parts = [self.piece(k) for k in range(a, b + 1) if os.path.exists(self.piece(k))]
        if not parts:
            return None
        i, j = a * self.size, min((b + 1) * self.size, len(self.vt))
        vt = np.array(self.vt[i:j])
        real = (vt[-1] - vt[0]) / max(len(vt) - 1, 1) * self.fps            # a camera seldom delivers exactly what it promises
        join(parts, out, real)
        R = [r for r in self.rows if vt[0] <= r[0] <= vt[-1]]
        R = np.array(R) if R else np.zeros((0, SIZE))
        R[:, AT["frame"]] -= i
        return dict(path=out, times=vt, rows=R)

    def close(self):
        self.on.close()

    def remove(self):
        shutil.rmtree(self.dir, ignore_errors=True)


def sweep(folder, tell=lambda s: None):
    """Pieces that are left after a crash or a power cut are put together to a video, which can be opened like any other."""
    for f in os.listdir(folder) if os.path.isdir(folder) else ():
        d = os.path.join(folder, f)
        if not f.startswith(".tape-") or not os.path.isdir(d):
            continue
        P = sorted(os.path.join(d, q) for q in os.listdir(d) if q.endswith(".ts"))
        last = max([os.path.getmtime(p) for p in P] + [os.path.getmtime(d)])
        if time.time() - last < 60:                          # another FoosEye may be using it
            continue
        try:
            if len(P) * PIECE >= 30:
                out = os.path.join(folder, "rescued_%s.mp4" % time.strftime("%Y-%m-%d_%H%M", time.localtime(last)))
                join([p for p in P if os.path.getsize(p)], out)
                tell("The last recording was cut off. Its video was saved: %s" % os.path.basename(out))
        except (RuntimeError, OSError):
            pass
        shutil.rmtree(d, ignore_errors=True)
