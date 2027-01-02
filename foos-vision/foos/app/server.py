"""The window talks to the program over this small web server. It listens only on this computer. With --lan the finished
picture (and nothing else) can also be seen from other computers in the same network, for example by OBS on another one.

  /              the window             /live        only the picture with graphics, for OBS (browser source)
  /live.mjpg     the same as MJPEG, for OBS (media source), VLC and others
  /pop           one picture in a window of its own: ?v=live or ?v=analytics
  /feed/...      pictures with numbers for the window: program (live), analytics, review. numbers: the numbers alone
  /api/...       everything else
"""
import json, os, struct, subprocess, sys, threading, time, traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse
from .. import VERSION
from . import again, archive, numbers
from .inputs import ask
from .overlay import LAYERS
from .settings import START
from .text import HERE
from .video import QUIET, clean, codec

WEB = os.path.join(HERE, "web")
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png", ".ico": "image/x-icon", ".ttf": "font/ttf"}
OPEN = ("/live", "/live.mjpg", "/feed/program", "/icon.svg")             # what other computers may see with --lan
SET = ("save", "every", "quality", "delay", "fps", "height", "title", "place", "limit", "breaks", "breaks_analytics", "exposure", "focus", "size", "theme")


class Wrong(Exception):
    pass


class Commands:
    """What the window can ask for. Every method is one command."""
    def __init__(self, engine, lan=False):
        self.g, self.player, self.lan, self.quit, self.file, self.seen = engine, None, lan, threading.Event(), None, 0
        self.lock = threading.RLock()
        self.later = again.Later(engine, self._put)

    # --- input
    def open(self, source, start=0, seconds=0, fast=False):
        source = str(source).strip().strip('"')
        if not source:
            raise Wrong("Choose a camera, a file or a link first.")
        st = self.g.st
        st["recent"] = ([source] + [s for s in st["recent"] if s != source])[:8]
        st.save()
        self.g.open(source, float(start or 0), float(seconds or 0), bool(fast))

    def close(self):
        self.g.close()

    def pause(self, on=None):
        self.g.paused = (not self.g.paused) if on is None else bool(on)

    def find_table(self):
        self.g.again = True

    def choose_file(self):
        return ask("file")

    # --- output
    def look(self, view="live", **on):
        """Switches of the live view or of the analytics view"""
        st = self.g.st
        st["look" if view == "live" else "look_analytics"].update({k: bool(v) for k, v in on.items() if k in dict.fromkeys(q[0] for q in LAYERS)})
        self.changed()

    def preview(self, view, on):
        """Show the picture of this view inside the window, or not. What goes out is not touched by it."""
        if view in self.g.st["preview"]:
            self.g.st["preview"][view] = bool(on)
            self.g.st.save()

    def names(self, red=None, blue=None):
        for k, v in (("red", red), ("blue", blue)):
            if v is not None:
                self.g.st["names"][k] = str(v)[:40]
        self.changed()

    def settings(self, **new):
        st = self.g.st
        for k, v in new.items():
            if k in SET:
                st[k] = v
            elif k == "replay":
                st["replay"].update({a: float(b) for a, b in v.items() if a in START["replay"]})
        self.changed()

    def changed(self):
        self.g.st.save()
        self.g.apply()

    def score(self, team, by):
        if team in ("red", "blue"):
            self.g.overlay.more[team] += int(by)
            self.g.touch()

    def replay(self, seconds=None):
        if not self.g.threads:
            raise Wrong("Nothing is running.")
        e = None if seconds else self.g.last_goal()
        self.g.replay(e, float(seconds or 8))

    def stop_replay(self):
        self.g.public.stop()
        self.g.touch()

    def card(self, kind=None):
        self.g.public.card = kind if kind in ("stats", "goals") else None
        self.g.touch()

    def record(self, on):
        self.g.record(bool(on))

    def virtual(self, on):
        self.g.virtual(bool(on))

    def scope(self, scope):
        self.g.scope = scope if scope in ("game", "match", "all") else "match"
        self.g.recount(now=True)

    # --- practice
    def practice(self, kind):
        self.g.practice("shooting" if kind == "shooting" else "match")

    def practice_now(self):
        self.g.practice_now()

    def practice_stop(self):
        self.g.practice_stop()

    def keep_last(self, minutes=2):
        if self.g.state != "running":
            raise Wrong("Nothing is running.")
        self.g.keep_last(min(float(minutes), 9))

    # --- saved games
    def path(self, file):
        f = os.path.basename(str(file))
        p = os.path.join(self.g.st["games"], f)
        if not f.endswith(".foos") or not os.path.exists(p):
            raise Wrong("There is no game %s" % f)
        return p

    def games(self):
        d, out = self.g.st["games"], []
        for f in os.listdir(d) if os.path.isdir(d) else ():
            if f.endswith(".foos"):
                try:
                    out.append(archive.about(os.path.join(d, f)))
                except Exception:
                    out.append(dict(file=f, broken=True, created=""))
        return sorted(out, key=lambda a: a["created"], reverse=True)

    def review(self, file=None):
        """Open a saved game in the player (or close it)"""
        from .player import Player
        with self.lock:
            if self.player:
                self.player.close()
                self.player, self.file = None, None
            if file:
                p = self.path(file)
                self.player, self.file = Player(p, self.g.st), os.path.basename(p)
                return dict(self.player.data(), file=self.file)

    def play(self, **k):
        if self.player:
            self.player.do(**{a: b for a, b in k.items() if a in ("t", "play", "rate", "clip", "graphics", "step", "look")})

    def notes(self, notes):
        """Save changed notes"""
        self._change(notes=[dict(n, title=str(n["title"])[:200], text=str(n.get("text", ""))[:2000]) for n in notes])

    def rename(self, title):
        self._change(about=dict(self.player.rep.about, title=str(title)[:80]))

    def _change(self, **files):
        with self.lock:
            if not self.player:
                raise Wrong("Open a game first.")
            f, pos, p = self.file, self.player.pos, self.path(self.file)
            self.player.close()
            try:
                archive.change(p, **files)
            finally:
                self.review(f)
                self.player.do(t=pos)

    # --- measuring again
    def measure(self, files):
        """These games are measured again, one after the other, while no camera and no video is running"""
        for f in files:
            self.later.add(self.path(f))

    def measure_stop(self, file=None):
        self.later.forget(self.path(file) if file else None)

    def _put(self, new, path):
        """The new numbers are ready. If the game is open, it is opened again"""
        with self.lock:
            f, pos = self.file, self.player.pos if self.player else 0
            mine = bool(self.player) and f == os.path.basename(path)
            if mine:
                self.player.close()
                self.player = None
            try:
                again.put(new, path)
            finally:
                if mine:
                    self.review(f)
                    self.player.do(t=pos)

    def delete(self, file):
        p = self.path(file)
        self.later.forget(p)
        if self.file == os.path.basename(p):
            self.review(None)
        os.remove(p)

    def export(self, file, tables=True, video=False, pictures=0, clips=False, graphics=True):
        """Takes a game apart into a folder beside it. -> folder"""
        from .overlay import Overlay
        p = self.path(file)
        d = p[:-5]
        r = archive.Replay(p)
        try:
            what = [k for k, on in (("tables", tables), ("video", video)) if on] + ([int(pictures)] if pictures else [])
            r.export(d, what)
            if clips:
                o = Overlay()
                o.look.update(self.g.st["look"])
                o.names, o.rods = r.about["names"], [(q.team, q.name) for q in r.table.rods]
                os.makedirs(os.path.join(d, "clips"), exist_ok=True)
                for i, n in enumerate(r.notes):
                    if n["kind"] in ("goal", "own") or n.get("mine"):
                        r.clip(n["t0"], n["t1"], os.path.join(d, "clips", clean("%03d_%s.mp4" % (i + 1, n["title"]))), o if graphics else None)
        finally:
            r.close()
        return d

    def folder(self, file=None):
        """Show the folder with the games"""
        d = self.g.st["games"]
        if file and os.path.isdir(os.path.join(d, os.path.basename(file)[:-5])):
            d = os.path.join(d, os.path.basename(file)[:-5])
        os.makedirs(d, exist_ok=True)
        if os.name == "nt":
            os.startfile(d)
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", d])

    def games_folder(self):
        d = ask("folder", "Where should the games be saved?")
        if d:
            self.g.st["games"] = d
            self.changed()
        return d

    def stop_program(self):
        self.quit.set()

    # --- questions
    def about(self):
        have = lambda n: __import__("importlib.util").util.find_spec(n) is not None
        return dict(layers=[dict(id=a, name=b, text=c) for a, b, c, _ in LAYERS], settings=dict(self.g.st), version=VERSION, encoder=codec(), links=have("yt_dlp"), virtual=have("pyvirtualcam"), lan=self.lan)

    def cameras(self):
        from ..source import cameras
        if self.g.live and self.g.state in ("opening", "searching", "running"):
            raise Wrong("Close the camera that is running first.")
        return [dict(no=i, width=w, height=h, fps=round(f)) for i, w, h, f in cameras()]


def handler(cmd):
    g = cmd.g

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def allowed(self, path):
            """Only this computer, asked by its own name: so no web page can reach the program through the browser"""
            near = self.client_address[0] in ("127.0.0.1", "::1", "::ffff:127.0.0.1")
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
            if near and host in ("127.0.0.1", "localhost", "::1"):
                return True
            return cmd.lan and path in OPEN

        def reply(self, body, kind="application/json", code=200, more=()):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in more:
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def js(self, o, code=200):
            self.reply(json.dumps(archive.plain(o)).encode(), code=code)

        def do_GET(self):
            u = urlparse(self.path)
            p, q = unquote(u.path), {k: v[-1] for k, v in parse_qs(u.query).items()}
            if not self.allowed(p):
                return self.js(dict(error="not allowed"), 403)
            try:
                if p.startswith("/feed/"):
                    return self.feed(p[6:])
                if p == "/live.mjpg":
                    return self.mjpeg()
                if p == "/api/status":
                    cmd.seen += 1                            # the window asks all the time while it is open
                    return self.js(dict(g.status(), again=cmd.later.status()))
                if p == "/api/numbers":
                    return self.js(dict(g.numbers, compare=numbers.compare(g.numbers)))
                if p == "/api/people":
                    return self.js(numbers.people(g.se) if g.se and g.se.scout else {k: [] for k in numbers.PEOPLE})
                if p in ("/api/about", "/api/games", "/api/cameras"):
                    return self.js(getattr(cmd, p[5:])())
                if p == "/api/file":                         # one saved game, to take it somewhere else
                    return self.send(cmd.path(q.get("file", "")))
                f = {"/": "index.html", "/live": "live.html", "/pop": "pop.html"}.get(p, p[1:])
                f = os.path.join(HERE, f) if f.startswith("fonts/") else os.path.join(WEB, f)
                f = os.path.normpath(f)
                if f.startswith(HERE) and os.path.isfile(f) and os.path.splitext(f)[1] in TYPES:
                    with open(f, "rb") as fh:
                        return self.reply(fh.read(), TYPES[os.path.splitext(f)[1]])
                self.js(dict(error="not found"), 404)
            except (ConnectionError, TimeoutError):
                pass
            except Exception as x:
                self.trouble(x)

        def trouble(self, x):
            if not isinstance(x, Wrong):
                traceback.print_exc()
            try:
                self.js(dict(error=str(x) or type(x).__name__), 400)
            except OSError:
                pass

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(min(n, 8 << 20))
            if not self.allowed(self.path) or self.headers.get("X-FoosEye") != "1" or not self.path.startswith("/api/do/"):
                return self.js(dict(error="not allowed"), 403)
            name = self.path[8:]
            f = getattr(cmd, name, None) if not name.startswith("_") else None
            if not callable(f) or name not in Commands.__dict__:
                return self.js(dict(error="unknown command"), 404)
            try:
                self.js(dict(ok=True, answer=f(**json.loads(body or b"{}"))))
            except Exception as x:
                self.trouble(x)

        def send(self, path):
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(os.path.getsize(path)))
            self.send_header("Content-Disposition", 'attachment; filename="%s"' % os.path.basename(path))
            self.end_headers()
            with open(path, "rb") as fh:
                while b := fh.read(1 << 20):
                    self.wfile.write(b)

        def channel(self, name):
            return dict(numbers=g.clean, program=g.program, analytics=g.private.out).get(name) if name != "review" else cmd.player and cmd.player.out

        def stream(self, name, write):
            """Every new picture of a channel, for as long as somebody listens. Who is slow misses pictures."""
            self.close_connection = True
            c, seen = self.channel(name), 0
            if c is not None:
                c.users += 1
            try:
                while not cmd.quit.is_set():
                    if self.channel(name) is not c:          # another game was opened
                        if c is not None:
                            c.users -= 1
                        c, seen = self.channel(name), 0
                        if c is not None:
                            c.users += 1
                            if name == "review" and cmd.player:
                                cmd.player.fresh = True
                    if c is None:
                        time.sleep(.2)
                        write(None)
                        continue
                    r = c.get(seen, 1.0)
                    write(r and r[1])
                    seen = r[0] if r else seen
            finally:
                if c is not None:
                    c.users -= 1

        def feed(self, name):
            if name not in ("numbers", "program", "analytics", "review"):
                return self.js(dict(error="not found"), 404)
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()

            def write(v):
                a, b = (json.dumps(archive.plain(v[0])).encode(), name != "numbers" and v[1] or b"") if v else (b"", b"")      # empty: still alive
                self.wfile.write(struct.pack(">II", len(a), len(b)) + a + b)
            self.stream(name, write)

        def mjpeg(self):
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=picture")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()

            def write(v):
                if v:
                    self.wfile.write(b"--picture\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(v[1]) + v[1] + b"\r\n")
            self.stream("program", write)
    return Handler


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"                    # on Windows this would let two programs use the same port

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            super().handle_error(request, client_address)


def serve(engine, port=8400, lan=False):
    """-> (commands, address). Takes the next free port if this one is used."""
    cmd = Commands(engine, lan)
    for p in list(range(port, port + 20)) + [0]:
        try:
            s = Server(("0.0.0.0" if lan else "127.0.0.1", p), handler(cmd))
            break
        except OSError:
            continue
    threading.Thread(target=s.serve_forever, daemon=True).start()
    cmd.port = s.server_address[1]
    return cmd, "http://127.0.0.1:%d/" % cmd.port
