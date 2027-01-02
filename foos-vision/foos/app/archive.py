"""One saved game in one file, name.foos. It is an ordinary zip file with

  about.json        what, when, who, result, how long
  video.mp4         the pictures, upright and without graphics
  track.npz         every measured picture: ball, sideways place and angle of every rod, hands, possession, score
  events.json       shots, passes, goals, catches, breaks ... with the way of the ball in metres
  stats.json        the numbers of every rod, both teams and every game;  report.txt: the same to read
  table.json        camera, measures of the table, teams: turns metres into picture points and back
  possessions.npz   every time a 3-rod had the ball, for the goalie and shooter analysis
  holds.npz         every time a 5-rod had the ball, for the analysis of passers and 5-rod defenders
  notes.json        moments that are worth looking at, and your own notes
  before/           only if the game was measured again: the numbers of the first time

"format" in about.json says what a file holds:
  1   until 28 December 2026. Some have no holds.npz and no values for the 5-rods, see FIELDS in tape.py
  2   also: "program" that measured it, "link" and "begins_at" (where it is in the original video), the pauses ("pauses" in about.json,
      "playing" for every line of track.npz: 1 = the ball was in play), and "before/"
What is missing in an old file can be added with "Measure again" (again.py), as long as the video is in it.

All times are seconds from the first picture of the video. Everything needed to train or test something later is in it:
the pictures, and what the program saw in each of them.
"""
import copy, csv, io, json, os, struct, tempfile, time, zipfile
import cv2
import numpy as np
from ..game import Game
from ..goalie import Goalie, save as save_possessions
from ..fiverod import save as save_holds
from .. import fast, playtime, program
from ..report import COLUMNS, inside, match_report, part, rods, spans, table, text_for
from .tape import AT, FIELDS, unpack
from .video import clean, run
from .view import Table, between, steady

FORMAT = 2
ENOUGH = .97                                                 # share of the pictures that has to be measured, else it is worth measuring them again
NUMBERS = ("about.json", "events.json", "stats.json", "table.json", "notes.json", "report.txt", "track.npz", "possessions.npz", "holds.npz")
TIMES = ("t", "hit_at", "seen", "marked", "played", "put", "since", "ready", "last", "t0", "t1", "at")


def plain(o):
    """Only things that json knows"""
    if isinstance(o, dict):
        return {str(k): plain(v) for k, v in o.items() if not str(k).startswith("_")}
    if isinstance(o, (list, tuple, np.ndarray)):
        return [plain(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if o != o else float(o)
    if isinstance(o, np.integer):
        return int(o)
    return bool(o) if isinstance(o, np.bool_) else o


def shift(e, by):
    """An event with its times counted from the beginning of the video"""
    e = {k: v for k, v in plain(e).items() if k not in ("known", "early", "done", "back")}
    for k in TIMES:
        if isinstance(e.get(k), (int, float)) and not isinstance(e.get(k), bool):
            e[k] = round(e[k] - by, 3)
    return e


def moved(se, by):
    """The same Session with all times counted from "by", for the report of one game"""
    s = copy.copy(se)
    s.game = copy.copy(se.game)
    s.log, s.game.holds = [shift(e, by) for e in list(se.log)], [shift(h, by) for h in list(se.game.holds)]
    s.line, s.begin, s.last = se.line.shifted(by), (se.begin or 0) - by, dict(se.last, t=se.last["t"] - by)
    return s


def write(folder, tape, se, t0, t1, kind="match", match=None, names=None, source="", title="", note=None, done=True, more=None, out=None, before=None):
    """Cuts a game out of the running tape. -> path of the new file, or None. se: the Session. more: also for about.json
    out: name of the file. before: files with the numbers of the first time, name -> content"""
    os.makedirs(folder, exist_ok=True)
    tmp = os.path.join(folder, ".new-%d" % (time.time() * 1000))
    try:
        c = tape.cut(t0, t1, tmp + ".mp4")
        if c is None:
            return None
        T, end = float(c["times"][0]), float(c["times"][-1])
        E = [e for e in sorted(se.log, key=lambda e: e["t"]) if T <= e["t"] <= end and (kind != "match" or t0 - 1 <= e["t"] <= t1 + 1)]
        if match:
            match = dict(shift({k: v for k, v in match.items() if k != "games"}, T), done=match["done"], games=[dict(shift(g, T), done=g["done"]) for g in match["games"]])
            text, data = match_report(moved(se, T), match)
            games = [{k: g[k] for k in ("no", "t0", "t1", "score", "winner", "done")} for g in match["games"]]
            result = dict(match["won"])
        else:
            where = [(t0 - T, t1 - T)]
            v = moved(se, T)
            data = part(v, where)
            text, games, result = "\n".join(text_for(v, where, data)), [], None
        v, where = moved(se, T), spans(match) if match else [(t0 - T, t1 - T)]
        P = [p for a, b in where for p in v.pauses(max(a, 0), min(b, end - T))]
        G = [g for a, b in where for g in playtime.playing([p for p in P if a <= p[0] < b], max(a, 0), min(b, end - T))]
        goals = {k: sum(e["team"] == k for e in data["goals"]) for k in ("red", "blue")}
        about = dict(format=FORMAT, made_by="FoosEye", created=time.strftime("%Y-%m-%dT%H:%M:%S"), kind=kind, title=title, source=str(source), names=names or {}, result=result, goals=goals,
                     games=games, complete=bool(done and (not match or match["games"][-1]["done"])), seconds=round(end - T, 1), play=[round(max(t0 - T, 0), 2), round(min(t1, end) - T, 2)], pictures=len(c["times"]), measured=len(c["rows"]),
                     width=tape.w, height=tape.h, fps=round((len(c["times"]) - 1) / max(end - T, 1e-3), 3),
                     program=program(), compiled=fast.ON, in_play=round(sum(b - a for a, b in G), 1), pauses=P)
        about.update(more or {})
        if about.pop("begins", None):                        # a file or a link: at this second of it the first picture is found
            about["begins_at"] = round(T, 2)
        about["wanted"] = bool(about.get("wanted") and about["measured"] < ENOUGH * about["pictures"])
        R = c["rows"].copy()
        R[:, 0] -= T
        A = {k: (R[:, AT[k]][:, 0] if n == 1 else R[:, AT[k]]) for k, n in FIELDS}
        A = {k: np.round(v, 4) if k == "t" else v.astype(np.int32) if k == "frame" else np.nan_to_num(v, nan=-1).astype(np.int8) if k in ("seen", "hand", "reach", "phase", "goalie", "score", "sets", "ways", "ways_side")
             else np.round(v, 1 if k == "angle" else 2 if k in ("conf", "soon", "soon_chip", "ways_soon") else 4).astype(np.float32) for k, v in A.items()}
        A["playing"] = playtime.within(A["t"], G).astype(np.int8)
        buf = io.BytesIO()
        np.savez_compressed(buf, video_t=np.round(c["times"] - T, 4), **A)
        men = se.scout.shooters(se.log)
        who = {id(p): m.name for m in men for p in m.p}
        S = [(p, g.name, who.get(id(p))) for g in se.scout.all() for p in g.p if T <= p.t0 <= end]
        pos = io.BytesIO()
        save_possessions(pos, sorted(S, key=lambda r: r[0].t0))
        B, M = se.scout.fives(se.log)
        who, five = {id(p): m.name for m in M for p in m.p}, io.BytesIO()
        save_holds(five, sorted(((p, b.name, who.get(id(p))) for b in B for p in b.p if T <= p.t0 <= end), key=lambda r: r[0].t0))
        about["possessions_begin_at"] = round(T, 3)          # their times are still those of the whole recording
        out = out or os.path.join(folder, clean("%s_%s%s" % (time.strftime("%Y-%m-%d_%H%M%S"), kind, ("_" + title) if title else "")) + ".foos")
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            js = lambda n, o: z.writestr(n, json.dumps(plain(o), indent=1, ensure_ascii=False))
            js("about.json", about)
            js("events.json", [dict(e, pause=True) if playtime.in_pause(e, P) else e for e in (shift(e, T) for e in E)])
            js("stats.json", data)
            js("table.json", Table.of(se.tr).data())
            js("notes.json", [shift(n, T) for n in note or []])
            z.writestr("report.txt", text)
            z.writestr("track.npz", buf.getvalue(), zipfile.ZIP_STORED)
            z.writestr("possessions.npz", pos.getvalue(), zipfile.ZIP_STORED)
            z.writestr("holds.npz", five.getvalue(), zipfile.ZIP_STORED)
            for n, b in (before or {}).items():
                z.writestr("before/" + n, b, zipfile.ZIP_STORED if n.endswith(".npz") else zipfile.ZIP_DEFLATED)
            z.write(tmp + ".mp4", "video.mp4", zipfile.ZIP_STORED)
        os.replace(tmp, out)
        return out
    finally:
        for f in (tmp, tmp + ".mp4"):
            if os.path.exists(f):
                os.remove(f)


def about(path):
    """Only the first page, for a list of many games"""
    with zipfile.ZipFile(path) as z:
        a = json.loads(z.read("about.json"))
    return dict(a, file=os.path.basename(path), megabytes=round(os.path.getsize(path) / 1e6, 1))


def change(path, **files):
    """Replaces small files inside, for example about=... or notes=... The video is not touched."""
    tmp = path + ".tmp"
    names = {k + ".json": v for k, v in files.items()}
    with zipfile.ZipFile(path) as a, zipfile.ZipFile(tmp, "w") as b:
        for i in a.infolist():
            if i.filename in names:
                b.writestr(i.filename, json.dumps(plain(names[i.filename]), indent=1, ensure_ascii=False), zipfile.ZIP_DEFLATED)
            else:
                with a.open(i) as x, b.open(zipfile.ZipInfo(i.filename, i.date_time), "w", force_zip64=True) if i.compress_type == zipfile.ZIP_STORED else _packed(b, i) as y:
                    while q := x.read(1 << 22):
                        y.write(q)
    os.replace(tmp, path)


def first_numbers(path):
    """The numbers of the first time, to keep them when a game is measured again: name -> content"""
    with zipfile.ZipFile(path) as z:
        L = z.namelist()
        d = "before/" if "before/about.json" in L else ""
        return {n: z.read(d + n) for n in NUMBERS if d + n in L}


def back(path):
    """Take the numbers of the first time again. Your notes, the title and the names stay as they are now. -> False if there are none"""
    with zipfile.ZipFile(path) as z:
        if "before/about.json" not in z.namelist():
            return False
        now, old = json.loads(z.read("about.json")), first_numbers(path)
        a, notes = json.loads(old["about.json"]), json.loads(z.read("notes.json"))
        a.update({k: now[k] for k in ("title", "names") if k in now}, wanted=False)
        old["about.json"] = json.dumps(a, indent=1, ensure_ascii=False)
        old["notes.json"] = json.dumps(sorted([n for n in json.loads(old["notes.json"]) if not n.get("mine")] + [n for n in notes if n.get("mine")], key=lambda n: n["t"]), indent=1, ensure_ascii=False)
        with zipfile.ZipFile(path + ".tmp", "w") as b:
            for n, v in old.items():
                b.writestr(n, v, zipfile.ZIP_STORED if n.endswith(".npz") else zipfile.ZIP_DEFLATED)
            with z.open("video.mp4") as x, b.open("video.mp4", "w", force_zip64=True) as y:
                while q := x.read(1 << 22):
                    y.write(q)
    os.replace(path + ".tmp", path)
    return True


def _packed(z, i):
    n = zipfile.ZipInfo(i.filename, i.date_time)
    n.compress_type = i.compress_type
    return z.open(n, "w")


class Replay:
    """A saved game, opened"""
    def __init__(self, path):
        self.path, self.z = path, zipfile.ZipFile(path)
        js = lambda n: json.loads(self.z.read(n))
        self.about, self.events, self.stats, self.notes = js("about.json"), js("events.json"), js("stats.json"), js("notes.json")
        if self.about["format"] > FORMAT:
            raise ValueError("This game was saved by a newer version of FoosEye.")
        self.table = Table.load(js("table.json"))
        self.track = dict(np.load(io.BytesIO(self.z.read("track.npz"))))
        self.vt = self.track["video_t"]
        self.t = self.track["t"]
        self.end = float(self.vt[-1])
        self.game = Game(self.table.prof, self.table.team)
        self._cap, self._i, self._tmp, self._last = None, 0, None, None

    @property
    def pauses(self):
        """When was the ball not in play? [(from, to, why)] For a game of format 1 it is worked out now"""
        a = self.about
        if "pauses" not in a:
            t0, t1 = a.get("play") or (0, self.end)
            a["pauses"] = [p for x, y in (spans(a) if a["games"] else [(t0, t1)]) for p in playtime.pauses(self.events, playtime.of_track(self.track), max(x, 0), min(y, self.end))] if len(self.t) else []
        return a["pauses"]

    @property
    def playing(self):
        """For every measured picture: was the ball in play?"""
        if "playing" in self.track:
            return self.track["playing"] > 0
        a = self.about
        return playtime.within(self.t, [g for x, y in (spans(a) if a["games"] else [a.get("play") or (0, self.end)]) for g in playtime.playing([p for p in self.pauses if x <= p[0] < y], max(x, 0), min(y, self.end))])

    @property
    def time(self):
        """How long, and how long in play? Like report.balance, also for a game of format 1"""
        a, on = self.about, self.playing
        W = [(max(x, 0), min(y, self.end)) for x, y in (spans(a) if a["games"] else [a.get("play") or (0, self.end)])]
        n, out = sum(y - x for x, y in W), dict(why={})
        for x, y, w in self.pauses:
            q = out["why"].setdefault(w, [0, 0.0])
            q[0], q[1] = q[0] + 1, round(q[1] + y - x, 1)
        return dict(out, seconds=round(n, 1), in_play=round(n - sum(y - x for x, y, _ in self.pauses), 1), seen=round(100 * float((self.track["seen"][on] > 0).mean()), 1) if on.any() else None)

    @property
    def report(self):
        return self.z.read("report.txt").decode("utf-8")

    def video(self):
        """Opens the video where it lies inside the file. If that does not work, a copy is made."""
        i = self.z.getinfo("video.mp4")
        with open(self.path, "rb") as fh:
            fh.seek(i.header_offset)
            a, b = struct.unpack("<HH", fh.read(30)[26:30])
        start = i.header_offset + 30 + a + b
        cap = cv2.VideoCapture("subfile,,start,%d,end,%d,,:%s" % (start, start + i.file_size, os.path.abspath(self.path).replace("\\", "/")), cv2.CAP_FFMPEG)
        if not cap.isOpened():
            if not self._tmp:
                d = tempfile.mkdtemp(prefix="fooseye-")
                self._tmp = self.z.extract("video.mp4", d)
            cap = cv2.VideoCapture(self._tmp)
        return cap

    def row(self, i, way=True):
        """The numbers of one measured picture as a moment. way: also where the ball was going"""
        o = np.full(sum(n for _, n in FIELDS), np.nan)
        for k, _ in FIELDS:
            if k in self.track:                              # games saved by an earlier version have less
                o[AT[k]] = self.track[k][i]
        o[0] = self.t[i]
        return unpack(o, self.game.path if way else None)

    def moment(self, t):
        """What was measured at this time (in between: worked out from the pictures before and after)"""
        if not len(self.t):
            return None
        j = int(np.searchsorted(self.t, t))
        a, b = max(j - 1, 0), min(j, len(self.t) - 1)
        if abs(self.t[b] - t) < 1e-3 or a == b:
            m = dict(self.row(b), t=t)
        else:
            m = between(self.row(a), self.row(b), t)
        i, j = np.searchsorted(self.t, [t - .35, t + .2])
        return steady(m, [self.row(q) for q in range(i, j)])

    def trail(self, t, long=.6):
        a, b = np.searchsorted(self.t, [t - long, t + 1e-3])
        ok = self.track["seen"][a:b] > 0
        return [(float(u), float(x), float(y)) for u, (x, y) in zip(self.t[a:b][ok], self.track["ball"][a:b][ok])]

    def frame(self, i):
        """Picture number i"""
        i = int(np.clip(i, 0, len(self.vt) - 1))
        if self._cap is None:
            self._cap, self._i = self.video(), 0
        if self._last is not None and i == self._i - 1:
            return self._last
        if i < self._i or i > self._i + 45:                  # jump; a few pictures ahead are simply read
            self._cap.set(cv2.CAP_PROP_POS_FRAMES, i)
            self._i = i
        while self._i <= i:
            ok, f = self._cap.read()
            if not ok:
                return self._last
            self._last, self._i = f, self._i + 1
        return self._last

    def at(self, t):
        return int(np.clip(np.searchsorted(self.vt, t + 1e-6, "right") - 1, 0, len(self.vt) - 1))

    def possessions(self):
        from ..goalie import load
        return load(io.BytesIO(self.z.read("possessions.npz")))

    def holds(self):
        """The same for the 5-rods. Games saved before 28 December 2026 do not have it"""
        from ..fiverod import load
        return load(io.BytesIO(self.z.read("holds.npz"))) if "holds.npz" in self.z.namelist() else []

    def close(self):
        if self._cap is not None:
            self._cap.release()
        self.z.close()
        if self._tmp:
            try:
                os.remove(self._tmp)
                os.rmdir(os.path.dirname(self._tmp))
            except OSError:
                pass

    # ------------------------------------------------------------ taking it apart
    def export(self, folder, what=("tables", "video")):
        """what: tables, video, or a number of pictures with labels for training. -> list of files"""
        os.makedirs(folder, exist_ok=True)
        out, p = [], lambda n: os.path.join(folder, n)
        if "tables" in what:
            for n in NUMBERS:
                if n in self.z.namelist():
                    out.append(self.z.extract(n, folder))
            T = self.track
            with open(p("track.csv"), "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                w.writerow(["seconds", "picture", "ball_x_m", "ball_y_m", "ball_m_s"] + ["%s_%d_%s" % (n, i, k) for i, n in enumerate(self.table.names) for k in ("slide_m", "angle_deg", "hand")] + ["possession_rod", "red", "blue", "in_play"])
                on = self.playing
                for i in range(len(self.t)):
                    b, s = T["ball"][i], T["seen"][i] > 0
                    w.writerow([round(float(self.t[i]), 3), int(T["frame"][i])] + ([round(float(b[0]), 4), round(float(b[1]), 4), round(float(T["speed"][i]), 2)] if s else ["", "", ""])
                               + [v for r in range(8) for v in (round(float(T["slide"][i][r]), 4), round(float(T["angle"][i][r]), 1), int(T["hand"][i][r]))] + [int(T["has"][i][0]), *(int(v) for v in T["score"][i]), int(on[i])])
            with open(p("events.csv"), "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                keys = ("t", "kind", "team", "rod", "to", "by", "result", "hit", "style", "grip", "speed_kmh", "section", "entry_cm", "waited", "lane", "level", "own_goal")
                w.writerow(keys)
                w.writerows([[e.get(k, "") for k in keys] for e in self.events])
            out += [p("track.csv"), p("events.csv")]
        if "video" in what:
            out.append(self.z.extract("video.mp4", folder))
        n = next((v for v in what if isinstance(v, int)), 0)
        if n:
            out += self._labels(folder, n)
        return out

    def _labels(self, folder, n):
        """Pictures with the place of the ball and every figure in them, ready for training (YOLO files, and labels.jsonl with
        everything). The labels come from the program itself, so look through them before you trust them."""
        for d in ("images", "labels"):
            os.makedirs(os.path.join(folder, d), exist_ok=True)
        base, W, H = clean(os.path.splitext(os.path.basename(self.path))[0]), self.about["width"], self.about["height"]
        conf = np.nan_to_num(self.track["conf"])
        rods = [i for i in range(8) if len(conf) and np.median(conf[:, i]) > 3]      # the goalkeeper nearest to the camera is behind the goal
        ok = np.where((self.track["seen"] > 0) & (conf[:, rods] > 3).all(1) & (self.track["reach"] <= 0))[0]
        pick = ok[np.linspace(0, len(ok) - 1, min(n, len(ok))).astype(int)] if len(ok) else []
        tb, out = self.table, []
        with open(os.path.join(folder, "labels.jsonl"), "a", encoding="utf-8") as fh:
            for i in pick:
                m, f, name = self.row(i), int(self.track["frame"][i]), "%s_%06d" % (base, self.track["frame"][i])
                im = self.frame(f)
                if im is None:
                    continue
                r, L, J = tb.prof["ball_diameter"] / 2, [], dict(image="images/%s.jpg" % name, seconds=float(self.t[i]), figures=[])
                c, e = tb.px(*m["ball"], r), tb.px(m["ball"][0] + r, m["ball"][1], r)
                q = float(np.hypot(*(c - e)))
                J["ball"] = dict(x=round(float(c[0]), 1), y=round(float(c[1]), 1), radius=round(q, 1), table_x=m["ball"][0], table_y=m["ball"][1])
                L.append((0, c[0] - q, c[1] - q, c[0] + q, c[1] + q))
                for rod, fig in zip(tb.rods, tb.figures(m)):
                    for a, b in zip(*fig) if rod.i in rods else ():      # foot, head
                        s = .30 * float(np.hypot(*(a - b))) + q * .35
                        J["figures"].append(dict(rod=rod.i, team=rod.team, foot=[round(float(v), 1) for v in a], head=[round(float(v), 1) for v in b], angle=m["rods"][rod.i][1]))
                        L.append((1 if rod.team == "red" else 2, min(a[0], b[0]) - s, min(a[1], b[1]) - s * .6, max(a[0], b[0]) + s, max(a[1], b[1]) + s * .6))
                J["hands"] = [bool(v[2]) for v in m["rods"]]
                with open(os.path.join(folder, "images", name + ".jpg"), "wb") as g:      # (imwrite cannot write to every folder on Windows)
                    g.write(cv2.imencode(".jpg", im, [1, 95])[1].tobytes())
                with open(os.path.join(folder, "labels", name + ".txt"), "w") as g:
                    for k, x0, y0, x1, y1 in L:
                        x0, x1, y0, y1 = max(x0, 0), min(x1, W), max(y0, 0), min(y1, H)
                        if x1 > x0 and y1 > y0:
                            g.write("%d %.5f %.5f %.5f %.5f\n" % (k, (x0 + x1) / 2 / W, (y0 + y1) / 2 / H, (x1 - x0) / W, (y1 - y0) / H))
                fh.write(json.dumps(plain(J)) + "\n")
                out.append(os.path.join(folder, "images", name + ".jpg"))
        with open(os.path.join(folder, "data.yaml"), "w") as fh:
            fh.write("path: .\ntrain: images\nval: images\nnames:\n  0: ball\n  1: red figure\n  2: blue figure\n")
        return out

    def hits(self, t):
        """Shots and passes of the last seconds, for their speed"""
        return [e for e in self.events if e["kind"] in ("shot", "GOAL", "pass", "pass lost") and 0 <= t - e["t"] < 3]

    def clip(self, t0, t1, out, overlay=None, rate=1.0):
        """A piece as its own video. overlay: with graphics. rate: .5 = slow motion"""
        from .video import Writer
        a, b = self.at(t0), self.at(t1)
        w = Writer(out, self.about["width"], self.about["height"], self.about["fps"], 2, wait=True)
        ev = [e for e in self.events if e["kind"] in ("shot", "GOAL", "pass") and e.get("path")]
        n = 0.0
        for i in range(a, b + 1):
            f = self.frame(i)
            if f is None:
                break
            if overlay:
                t = float(self.vt[i])
                f = overlay.draw(f.copy(), self.table, self.moment(t), [e for e in ev if abs(e["t"] - t) < 13], self.trail(t), hits=self.hits(t))
            n += 1 / rate
            while w.n < n:
                w.put(f)
        return w.close()
