"""FoosEye: watches table football and tells what happens.

  python fooseye.py                             the window
  python fooseye.py SOURCE                      the window, with this video opened
  python fooseye.py stream SOURCE               without a window: the picture with graphics for OBS, see --help
  python fooseye.py analyse SOURCE              work through a video as fast as possible: events, reports, saved games
  python fooseye.py track SOURCE                the small tracking window, same as run.py
  python fooseye.py games                       the saved games
  python fooseye.py games show FILE             report of one game
  python fooseye.py games export FILE ...       take games apart: tables, video, clips, pictures with labels for training
  python fooseye.py games render FILE OUT.mp4   the whole game as a video with graphics
  python fooseye.py games again FILE ...        measure every picture of these games again (--back: take the first numbers again)
  python fooseye.py fetch LINK                  only save the video behind a link
  python fooseye.py value [FILE ...]            what is the ball worth on each rod? Built-in, or counted in your own games
  python fooseye.py cameras                     which cameras are there?
  python fooseye.py check                       is everything installed?
  python fooseye.py --version

SOURCE is a camera number (0, 1, ...), a video file, or a link: YouTube, Facebook, Twitch, rtsp://..., ...m3u8
"""
import argparse, json, multiprocessing, os, signal, sys, threading, time
for _k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):      # small sums are quicker without help. Must be set before numpy is loaded
    os.environ.setdefault(_k, "1")

LOGO = """
     _.-(_)-._
O==<====[#]====>==O  FoosEye
     '-./_\\.-'
"""


def parser():
    a = argparse.ArgumentParser(prog="fooseye", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = a.add_subparsers(dest="what", metavar="COMMAND")
    p = s.add_parser("app", help="the window")
    p.add_argument("source", nargs="?")
    p = [p, s.add_parser("stream", help="without a window, for OBS")]
    p[1].add_argument("source")
    p[1].add_argument("--record", metavar="OUT.mp4", help="also save the picture with graphics")
    p[1].add_argument("--virtual-camera", action="store_true", help="also as a camera for OBS, Teams, Zoom")
    p[1].add_argument("--show", metavar="A,B", help="graphics to show: " + "score, clock, trail, speed, shot, way, goal, replay, direction, rod, open, table, figures, logo")
    p[1].add_argument("--red", help="name of the red team")
    p[1].add_argument("--blue", help="name of the blue team")
    for q in p:
        q.add_argument("--start", type=float, default=0, help="seconds into the video")
        q.add_argument("--port", type=int, help="address of the window, default 8400")
        q.add_argument("--lan", action="store_true", help="other computers in the network may see the picture (only that)")
        q.add_argument("--no-save", action="store_true", help="do not keep the matches")
    p[0].add_argument("--no-window", action="store_true", help="only start the program; open the address yourself")
    p = s.add_parser("analyse", help="work through a video as fast as possible")
    p.add_argument("source")
    p.add_argument("--start", type=float, default=0)
    p.add_argument("--seconds", type=float, default=0)
    p.add_argument("--out", help="folder for reports, default: results")
    p.add_argument("--no-save", action="store_true", help="only the reports, no .foos files")
    p.add_argument("--quiet", action="store_true", help="do not print every event")
    s.add_parser("track", help="the small tracking window (run.py)", add_help=False)
    p = s.add_parser("games", help="saved games").add_subparsers(dest="do", metavar="DO")
    q = p.add_parser("list", help="all games")
    q.add_argument("--json", action="store_true")
    q = p.add_parser("show", help="report of one game")
    q.add_argument("file")
    q.add_argument("--json", action="store_true", help="all statistics as json")
    q = p.add_parser("export", help="take games apart")
    q.add_argument("file", nargs="+")
    q.add_argument("--to", help="folder, default: beside the game")
    q.add_argument("--video", action="store_true", help="the video without graphics")
    q.add_argument("--clips", action="store_true", help="a short video of every goal")
    q.add_argument("--pictures", type=int, default=0, metavar="N", help="N pictures of every game with labels for training; all games go into one folder")
    q.add_argument("--no-tables", action="store_true")
    q = p.add_parser("render", help="the whole game with graphics")
    q.add_argument("file")
    q.add_argument("out")
    q.add_argument("--start", type=float, default=0)
    q.add_argument("--seconds", type=float, default=0)
    q = p.add_parser("again", help="measure every picture again")
    q.add_argument("file", nargs="+")
    q.add_argument("--back", action="store_true", help="take the numbers of the first time again")
    q.add_argument("--to", help=argparse.SUPPRESS)
    p = s.add_parser("fetch", help="save the video behind a link")
    p.add_argument("link")
    p = s.add_parser("value", help="what is the ball worth on each rod?")
    p.add_argument("file", nargs="*", help="saved games to count it in, instead of the built-in numbers")
    p.add_argument("--json", action="store_true")
    s.add_parser("cameras", help="which cameras are there?")
    s.add_parser("check", help="is everything installed?")
    return a


def window(o, headless=False):
    from foos.app.engine import Engine
    from foos.app.server import serve
    from foos.app.settings import HOME, Settings
    from foos.app.window import show, until_closed
    from foos.app import speed
    speed.prepare()
    st = Settings()
    if o.no_save:
        st["save"] = False
    g = Engine(st)
    cmd, url = serve(g, o.port or st["port"], o.lan)
    print("%s\n  window      %s\n  for OBS     %slive   (browser source, 1920 x 1080)" % (LOGO, url, url))
    if o.lan:
        import socket
        print("  other computers: http://%s:%d/live" % (socket.gethostbyname(socket.gethostname()), cmd.port))
    print("  end with Ctrl+C\n")
    if headless:
        if o.show:
            g.overlay.look.update({k: k in o.show.replace(" ", "").split(",") for k in g.overlay.look})
        g.overlay.names = dict(red=o.red or st["names"]["red"], blue=o.blue or st["names"]["blue"])
    if o.source:
        g.open(o.source, o.start)
    w = None if headless or o.no_window else show(url, HOME)
    if w:
        threading.Thread(target=until_closed, args=(w, cmd), daemon=True).start()
    said, started = "", None
    for s in ("SIGTERM", "SIGBREAK"):                        # asked to stop: finish properly
        if hasattr(signal, s):
            signal.signal(getattr(signal, s), lambda *a: cmd.quit.set())
    try:
        while not cmd.quit.wait(.3):
            if g.note != said:
                said = g.note
                print("%s  %s" % (time.strftime("%H:%M:%S"), said), flush=True)
            if headless and g.state == "running" and not started and g.ring:
                started = True
                if o.record:
                    g.record(True, os.path.abspath(o.record))
                if o.virtual_camera:
                    g.virtual(True)
            if headless and (g.state == "error" or g.state == "ended" and not any(t.is_alive() for t in g.threads)):
                break
    except KeyboardInterrupt:
        print("\nFinishing")
    cmd.review(None)
    cmd.later.close()
    g.close()
    speed.stop()
    if g.note != said:
        print(g.note)
    return int(g.state == "error")


def analyse(o):
    """Like the engine, but without showing anything: only the tracker, the tape and the reports"""
    from run import clock, describe, save_all
    from foos.app.engine import Engine
    from foos.app.settings import FILMS, Settings
    st = Settings()
    st["save"] = st["save"] and not o.no_save
    g = Engine(st)
    g.open(o.source, o.start, o.seconds, fast=True)
    said, n, t0 = None, 0, time.time()
    try:
        while any(t.is_alive() for t in g.threads[:1]):
            time.sleep(.3)
            if g.note != said:
                said = g.note
                print("            %s" % said, flush=True)
            L = g.se.log if g.se else []
            for e in L[n:]:
                if not o.quiet and e["kind"] not in ("counter found", "ball waiting"):
                    print("%8s  %s" % (clock(e["t"]), describe({k: v for k, v in e.items() if k != "known"})), flush=True)
            n = len(L)
    except KeyboardInterrupt:
        print("\nFinishing")
        g.on = False
    for t in g.threads[:1]:
        t.join()
    if g.note != said:
        print("            %s" % g.note)
    if g.se is None or not g.se.last:
        return 1
    out = o.out or os.path.join(FILMS, "results")
    os.makedirs(out, exist_ok=True)
    from foos.app.video import clean
    base = os.path.join(out, clean(g.title))
    for e in g.se.log:
        e.pop("known", None)
    print("\n" + save_all(g.se, g.se.last["t"], base) + "\n%.0f s of video in %.0f s. Reports: %s_*" % (g.se.last["t"] - o.start, time.time() - t0, base))
    for s in g.saved:
        print("Game: %s" % os.path.join(st["games"], s["file"]))
    g.quit = True
    return 0


def saved(names, folder):
    """The game files behind these names. Also without folder or ending, and with * (Windows leaves that to the program)"""
    import glob
    out = []
    for n in names:
        L = [f for q in (n, os.path.join(folder, n), os.path.join(folder, n + ".foos")) for f in sorted(glob.glob(q)) or [q] if f.endswith(".foos") and os.path.isfile(f)]
        if not L:
            sys.exit("There is no game %s" % n)
        out += [f for f in dict.fromkeys(L) if f not in out]
    return out


def games(o):
    from foos.app import archive
    from foos.app.overlay import Overlay
    from foos.app.settings import Settings
    from foos.app.video import clean
    st = Settings()
    if o.do == "again":
        from foos.app import again, speed
        if o.to:                                             # started by the window
            return again.child(o.file[0], o.to)
        speed.prepare()
        for f in saved(o.file, st["games"]):
            n, t = os.path.basename(f), time.time()
            if o.back:
                print("%s: %s" % (n, "the first numbers are back" if archive.back(f) else "there are no other numbers"))
                continue
            new = os.path.join(os.path.dirname(os.path.abspath(f)), ".again-%d.foos" % (t * 1000))
            try:
                d = again.measure(f, new, tell=lambda part: print("\r%s: %3.0f%%" % (n, 100 * part), end="", flush=True))
                again.put(new, f)
            finally:
                if os.path.exists(new):
                    os.remove(new)
            print("\r%s: measured %d of %d pictures, before %d. Goals red %d, blue %d, before %d, %d. %.0f s" % (n, d["measured"][1], d["pictures"], d["measured"][0], d["goals"][1]["red"], d["goals"][1]["blue"], d["goals"][0]["red"], d["goals"][0]["blue"], time.time() - t))
        return 0
    find = lambda f: saved([f], st["games"])[0]

    def dressed(r):
        v = Overlay()
        v.look.update(st["look"])
        v.names, v.place, v.limit, v.rods = r.about["names"], st["place"], st["limit"], [(q.team, q.name) for q in r.table.rods]
        return v
    if o.do in (None, "list"):
        L = [archive.about(os.path.join(st["games"], f)) for f in sorted(os.listdir(st["games"])) if f.endswith(".foos")] if os.path.isdir(st["games"]) else []
        if getattr(o, "json", False):
            print(json.dumps(L, indent=1))
        else:
            for a in L:
                print("%-46s %-9s %5d:%02d %7.0f MB  %s" % (a["file"], a["kind"], a["seconds"] // 60, a["seconds"] % 60, a["megabytes"], ", ".join("%s-%s" % (g["score"]["red"], g["score"]["blue"]) for g in a["games"] if g["score"]) or "goals %d-%d" % (a["goals"]["red"], a["goals"]["blue"])))
            print("%d games in %s" % (len(L), st["games"]))
        return 0
    if o.do == "show":
        r = archive.Replay(find(o.file))
        print(json.dumps(r.stats, indent=1) if o.json else r.report)
        r.close()
    if o.do == "export":
        o.file = saved(o.file, st["games"])
        for f in o.file:
            r = archive.Replay(f)
            d = o.to and (o.to if o.pictures and len(o.file) > 1 and o.no_tables else os.path.join(o.to, os.path.splitext(os.path.basename(f))[0])) or os.path.splitext(f)[0]
            what = ([] if o.no_tables else ["tables"]) + (["video"] if o.video else []) + ([o.pictures] if o.pictures else [])
            n = r.export(d, what)
            if o.clips:
                os.makedirs(os.path.join(d, "clips"), exist_ok=True)
                v = dressed(r)
                for i, q in enumerate(q for q in r.notes if q["kind"] == "goal"):
                    n.append(r.clip(q["t0"], q["t1"], os.path.join(d, "clips", clean("%03d_%s.mp4" % (i + 1, q["title"]))), v))
            r.close()
            print("%s: %d files in %s" % (os.path.basename(f), len(n), d))
    if o.do == "render":
        r = archive.Replay(find(o.file))
        end = o.start + o.seconds if o.seconds else r.end
        print(r.clip(o.start, end, o.out, dressed(r)) or "failed")
        r.close()
    return 0


def value(o):
    """The table behind "what the rods earned" """
    from foos import value as V
    L = []
    if o.file:
        from foos.app import archive
        from foos.app.settings import Settings
        B = []
        for f in saved(o.file, Settings()["games"]):
            r = archive.Replay(f)
            B += V.back(r.stats.get("balls") or [])
            r.close()
        for k in ("doubles", "singles"):
            T = V.count([q for q in B if q["players"] == k])
            if T.sum(1).min() >= 5:
                L.append((k, V.Values(T), "%d balls in these games%s" % (T.sum(), "" if T.sum() > 1000 else ". Fewer than 1000: only a hint")))
        if not L:
            print("There is not enough in these games.")
            return 1
    else:
        with open(V.FILE, encoding="utf-8") as f:
            d = json.load(f)
        L = [(k, V.model(k), "%d games, %d balls%s" % (d[k]["games"], sum(map(sum, d[k]["counts"])), "" if k == "doubles" else ". So few that %d balls of doubles are mixed in for each rod" % V.MIX)) for k in ("doubles", "singles")]
    if o.json:
        print(json.dumps({k: dict(units=V.UNITS, columns=V.TO, counts=m.T.round(1).tolist(), value=[round(float(v), 4) for v in m.v]) for k, m, _ in L}, indent=1))
        return 0
    for k, m, note in L:
        p = V.next_goal(m.T)
        print("%s   (%s)\n\n%-20s %6s %9s   where the ball goes next, of 100 balls\n%-20s %6s %9s   " % (k.upper(), note, "the ball is on", "worth", "makes the", "", "", "next goal") + " ".join("%13s" % c for c in ("goal",) + V.TO[:6] + ("goal against",)))
        for u in range(3):
            q = 100 * m.T[u] / m.T[u].sum()
            print("%-20s %6s %8.1f%%   " % (V.SHOWN[u], V.signed(m.v[u], 3), 100 * p[u]) + " ".join("%13.1f" % v for v in [q[6]] + list(q[:6]) + [q[7]]))
        if o.file:
            print("average of all %s: " % k + ", ".join("%s %s" % (V.SHOWN[u], V.signed(V.model(k).v[u], 3)) for u in range(3)))
        print()
    print("worth = chance to make the next goal - chance that the other team makes it. 0 = even, 1 = a goal, -1 = a goal against")
    return 0


def check():
    from importlib import metadata
    import cv2
    from foos import fast
    from foos.app.video import codec, ffmpeg
    from foos.app.window import browser
    v = lambda n: next((metadata.version(k) for k in (n,) if _has(k)), None)
    rows = [("Python", sys.version.split()[0], True, ""), ("OpenCV", cv2.__version__, True, ""), ("Pillow", v("pillow"), True, "pip install pillow"), ("tracker", fast.KIND, False, "" if fast.ON else "slower: the compiled part cannot be loaded here"), ("ffmpeg", ffmpeg(), True, "pip install imageio-ffmpeg"), ("video encoder", codec(), True, ""),
            ("yt-dlp (links)", v("yt-dlp"), False, "pip install -r requirements-extra.txt"), ("deno (YouTube links)", v("deno"), False, "pip install -r requirements-extra.txt"), ("pyvirtualcam (virtual camera)", v("pyvirtualcam"), False, "pip install -r requirements-extra.txt, and OBS"), ("browser for the window", browser(), False, "Edge or Chrome")]
    for n, x, need, how in rows:
        print("  %-32s %s" % (n, x or ("MISSING" if need else "not there") + ("  (%s)" % how if how else "")))
    return int(any(need and not x for _, x, need, _ in rows))


def _has(name):
    from importlib import metadata
    try:
        return bool(metadata.version(name))
    except metadata.PackageNotFoundError:
        return False


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["--ask"]:                                # the program starts itself for choosing a file, see inputs.ask
        from foos.app.window import asked
        return asked(*argv[1:5])
    if argv[:1] == ["--version"]:
        from foos import VERSION
        return print("FoosEye " + VERSION)
    if argv[:1] == ["track"]:
        import run
        sys.argv = ["fooseye.py track"] + argv[1:]
        return run.main()
    if not argv or argv[0] not in ("app", "stream", "analyse", "games", "fetch", "value", "cameras", "check", "-h", "--help"):
        argv.insert(0, "app")                                # only options or a video: the window
    o = parser().parse_args(argv)
    if o.what in (None, "app"):
        return window(o)
    if o.what == "stream":
        return window(o, True)
    if o.what == "analyse":
        return analyse(o)
    if o.what == "games":
        return games(o)
    if o.what == "check":
        return check()
    if o.what == "value":
        return value(o)
    if o.what == "cameras":
        from foos.source import cameras
        L = cameras()
        for i, w, h, f in L:
            print("camera %d: %d x %d, %.0f pictures per second" % (i, w, h, f))
        return print("no camera found") if not L else 0
    if o.what == "fetch":
        from foos.app.inputs import SourceError, fetch
        from foos.app.settings import Settings
        try:
            print("\n" + fetch(o.link, Settings()["downloads"], lambda s, part=None, more="": print("\r%s %s %s     " % (s, "" if part is None else "%.0f%%" % (100 * part), more), end="", flush=True)))
        except SourceError as x:
            print(x)
            return 1


if __name__ == "__main__":
    multiprocessing.freeze_support()                         # as an .exe, the second process starts this file again: it must not open a second window
    sys.exit(main())
