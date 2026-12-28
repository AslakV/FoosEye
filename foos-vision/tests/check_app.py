"""Do the parts around the tracker work? Needs no video: it makes its own pictures.

  python tests/check_app.py
"""
import json, os, sys, tempfile, threading, time, urllib.error, urllib.request
import numpy as np
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
os.environ["FOOSEYE_HOME"] = HOME = tempfile.mkdtemp(prefix="fooseye-test-")
sys.path.insert(0, ROOT)
from foos.app import archive, inputs, overlay, review, speed, tape, video
from foos.app.engine import Engine, Item, lines, packet
from foos.app.server import OPEN, serve
from foos.app.settings import Settings
from foos.app.view import Table, between, steady
from foos.goalie import Goalie, load
from foos.shooter import Shooter
from foos.source import Ahead
from foos.table import load_profile

W, H, FPS = 640, 360, 30
bad = []


def check(name, ok):
    print("  %-62s %s" % (name, "ok" if ok else "BAD"))
    if not ok:
        bad.append(name)


def moment(t):
    """A made up game: the ball goes round, the rods slide"""
    s = np.sin(t)
    return dict(t=t, ball=(.2 * s, .4 * np.cos(t)) if t % 5 > .5 else None, speed=2.5, missing=0.0, last=[0.0, 0.0], rods=[(.05 * s, 40 * s, i % 2 == 0, .9) for i in range(8)], reach=False,
                pos=(5, t % 9, True), way=None, goalie=dict(rod=5, now=[.01, -.01, .02, 0, .01], soon=[.8, .2, .5, .3, .9], known=20, diagonal=dict(now=[.01, -.02], soon=[.4, .8])), score=dict(red=1, blue=2), sets=dict(red=0, blue=1),
                phase=dict(kind="match", match=1, game=2, pause=False))


class FakeScout:
    def __init__(self, P, G):
        self.P, self.G = P, G

    def shooters(self, log):
        return [self.P]

    def all(self):
        return [self.G]


class FakeSession:
    """What archive.write asks of a Session"""
    def __init__(self, tb):
        class O:
            brk = None
        self.tr = O()
        self.tr.cam, self.tr.prof, self.tr.team, self.tr.rods = tb.cam, tb.prof, tb.team, tb.rods
        self.game = O()
        self.game.names, self.game.side, self.game.team, self.game.holds = tb.names, [r.side for r in tb.rods], tb.team, [dict(rod=5, t0=2.0, t1=20.5), dict(rod=2, t0=21.0, t1=24.0)]
        self.log = [dict(t=6.0, kind="shot", rod=5, team="blue", result="saved", by=6, hit="squared", style="pull", grip="snake", speed_kmh=30.0, section=5, path=[[0, .16], [.05, .6]], hit_at=5.98),
                    dict(t=11.0, kind="GOAL", rod=5, team="blue", own_goal=False, hit="straight", speed_kmh=41.0, section=1, entry_cm=-8.0, path=[[0, -.16], [-.08, -.61]], known=12.0),
                    dict(t=13.0, kind="pass lost", rod=4, team="red", by=3, lane="wall"), dict(t=14.0, kind="loose ball caught", rod=3, team="blue", level="hard")]
        self.scout = FakeScout(Shooter("blue 1"), Goalie("red 1"))
        for p, g, s in load(os.path.join(ROOT, "tests", "shooters.npz"))[:20]:
            self.scout.G.add(p)
            self.scout.P.add(p, self.scout.G)


def main():
    prof = load_profile()
    tb = Table.load(dict(camera=[1.2, 0, 2.3, 0, 0, 0, .15, 2.2], width=W, height=H, team=dict(L="blue", R="red"), profile=prof, feet=[[0.0] * r["figures"] for r in prof["rods"]]))
    print("inputs")
    for n, k in (("0", "camera"), ("C:\\Videos\\final.MP4", "file"), ("https://www.youtube.com/watch?v=x", "link"), ("https://fb.watch/abc/", "link"), ("rtsp://1.2.3.4/live", "stream"), ("https://a.b/c.m3u8?x=1", "stream"), ("https://a.b/c.mp4", "file")):
        check("%s is a %s" % (n, k), inputs.kind(n) == k)
    check("a link can say where to start", [inputs.begins(q) for q in ("https://www.youtube.com/watch?v=x&t=15507s", "https://youtu.be/x?t=1h2m3s", "https://youtu.be/x?cat=5")] == [15507, 3723, 0])

    class Film:
        fps, n = 30.0, 0

        def read(self):
            self.n += 1
            return (self.n / 30, np.zeros((4, 4, 3), np.uint8)) if self.n <= 40 else None
    a = Ahead(Film())
    L = [a.read() for _ in range(42)]
    check("reading ahead gives every picture once and in order, then the end", [round(q[0] * 30) for q in L[:40]] == list(range(1, 41)) and L[40] is L[41] is None)
    a = Ahead(Film())
    a.close()
    check("and it stops when it is closed", not a.th.is_alive())
    G = Goalie("red 1")
    for p, g, s in load(os.path.join(ROOT, "tests", "shooters.npz"))[:6]:
        G.add(p)
    G.forecast(np.zeros(5))
    check("long sums come back the same from the second process", json.dumps(archive.plain(speed.aside(speed.habits, G))) == json.dumps(archive.plain(G.habits())) and speed._pool is not None)
    speed.stop()
    print("numbers")
    m = moment(3.3)
    q = tape.unpack(tape.pack(m))
    check("a moment comes back as it was", np.allclose(q["ball"], m["ball"]) and q["pos"] == m["pos"] and q["phase"] == m["phase"] and q["score"] == m["score"] and np.allclose([r[:2] for r in q["rods"]], [r[:2] for r in m["rods"]]))
    check("... with the diagonal shots", np.allclose(q["goalie"]["diagonal"]["soon"], [.4, .8], atol=.01) and np.allclose(q["goalie"]["soon"], m["goalie"]["soon"], atol=.01))
    b = between(moment(1.0), moment(1.1), 1.05)
    check("in between is in between", abs(b["ball"][0] - .2 * np.sin(1.05)) < .001)
    print("graphics")
    o = overlay.Overlay()
    o.rods = [(r.team, r.name) for r in tb.rods]
    o.look = {k: True for k in o.look}
    E = [dict(t=3.0, kind="shot", rod=5, team="blue", result="saved", hit="chip", path=[[0, .16], [.05, .6]], speed_kmh=30.0)]
    for size in ((1920, 1080), (640, 360), (720, 1280)):
        im = np.full((size[1], size[0], 3), 90, np.uint8)
        o.draw(im, tb, m, E, [(3.2, 0, 0), (3.25, .02, .1), (3.3, .03, .2)])
        o.draw(im, tb, m, E, [], replay=.4)
        o.draw(im, tb, m, E, [], card=dict(kind="stats", title="x", rows=[("Goals", 1, None, "1", "-")]))
        o.draw(im, tb, m, E, [], card=dict(kind="goals", title="x", goals=[dict(team="red", section=1, entry_cm=-9)]))
        check("everything can be drawn on %d x %d" % size, im.std() > 5)
    json.dumps(packet(tb, m, W, H)), json.dumps(lines(tb, W, H))
    # every team is shown on the side where it stands
    other = Table.load(dict(tb.data(), team=dict(L="red", R="blue")))
    half = lambda t, team: (lambda im: [np.abs(im[:, a:b].astype(int) - overlay.TEAM[team]).sum(2).min() < 30 for a, b in ((0, 960), (960, 1920))])(o.draw(np.zeros((1080, 1920, 3), np.uint8), t, m, [], [], card=dict(kind="stats", title="", rows=[("Goals", 3, 3, "3", "3")])))
    o.look = {k: False for k in o.look}
    check("statistics: each team on its own side of the table", tb.sides() == ("blue", "red") and other.sides() == ("red", "blue") and half(tb, "red") == [False, True] and half(tb, "blue") == [True, False] and half(other, "red") == [True, False])
    # the goal banner stays during the replay, also before the ball is in, and never over that goal
    o.look = {k: k == "goal" for k in o.look}
    def banner(e, h):                                        # what the goal adds to a picture of the replay: from which line to which
        im = [o.draw(np.full((h, 1920, 3), 90, np.uint8), tb, m, [], [], replay=.4, goal=g) for g in (None, e)]
        q = np.where((im[0] != im[1]).any((1, 2)))[0]
        return (int(q.min()), int(q.max())) if len(q) else None
    near, y = tb.team["L"], {}
    e = lambda team: dict(t=3.4, kind="GOAL", rod=5, team=team, hit="chip", speed_kmh=30.0, section=1, entry_cm=-8.0, path=[[0, .16], [.05, .6]])
    line = tb.scaled(1920, 1080).px(0, -prof["field_length"] / 2)[1]      # the near goal is below this picture, so the second one is higher
    tall = int(line + 120)
    y = [banner(e(near), 1080), banner(e(near), tall), banner(e(tb.team["R"]), tall)]
    check("the goal details stay during the replay", None not in y and y[0][0] > 540)
    check("they are at the top if they would cover the goal", None not in y and y[1][1] < tall / 2 < y[2][0])
    o.look = {k: k == "open" for k in o.look}
    for rod in (5, 2):                                       # the bars at the goal, with and without the diagonals in front of them, and from an old saved game
        P, base = [], dict(m["goalie"], rod=rod)
        for g in (base, dict(base, diagonal=None), dict(base, now=[-.05] * 5, diagonal=dict(now=[-.05, -.05], soon=[.4, .8])), dict(base, soon=[.8, .9, .5, .3, .9]), dict(base, show=.5), dict(base, soon=None)):
            im = np.full((720, 1280, 3), 90, np.uint8)
            o.draw(im, tb, dict(m, goalie=g), [], [])
            P.append(im)
        rows = [np.where((im != 90).any((1, 2)))[0] for im in P]
        front = (lambda y: y.max() if rod == 2 else -y.min())        # the far goal is at the top, so in front of it is lower in the picture
        check("open goal against rod %d: the diagonals are in front of the five" % rod, front(rows[0]) > front(rows[1]) + 20 and np.ptp(np.where((P[0] != 90).any((0, 2)))[0]) == np.ptp(np.where((P[1] != 90).any((0, 2)))[0]))
        y = rows[0].max() - 8 if rod == 2 else rows[0].min() + 8                # at the end where the shooter is they stand apart, at the goal they meet
        x = [np.where((P[0][q] != 90).any(1))[0] for q in (y, y + (-28 if rod == 2 else 28) * 720 // 1080)]
        check("... and lean from the outside into the centre", np.diff(x[0]).max() > np.diff(x[1]).max() + 5)
        check("... it shows how much, and nothing blinks when a way closes", (P[0] == P[2]).all() and (P[0] != P[3]).any() and not len(rows[5]) and 0 < np.abs(P[4].astype(int) - 90).max() < np.abs(P[0].astype(int) - 90).max())
    # a calm forecast: jumps are spread, a gap of a moment is not seen, and it fades out
    at = lambda i, q: dict(moment(i / 30), goalie=q and dict(m["goalie"], soon=[q] * 5))
    M = [at(i, None if i in (20, 21, 22) or i > 45 else .2 if i % 2 else .8) for i in range(70)]
    S = [steady(q, M) for q in M]
    v = np.array([q["goalie"]["soon"][0] if q["goalie"] else np.nan for q in S])
    show = np.array([q["goalie"]["show"] if q["goalie"] else 0 for q in S])
    check("the forecast is calm", np.nanmax(np.abs(np.diff(v[8:46]))) < .06 and show[8:44].min() == 1 and show[60:].max() == 0 and np.abs(np.diff(show)).max() < .35 and steady(None, M) is None)
    print("video and saved games (encoder: %s)" % video.codec())
    if not video.codec():
        check("ffmpeg is there", False)
        return finish()
    T = tape.Tape(HOME, W, H, FPS, 1, wait=True)
    for i in range(30 * FPS):                                # 30 seconds; every third picture is not measured
        t = i / FPS
        f = np.full((H, W, 3), 60, np.uint8)
        f[:, int(W * t / 30):int(W * t / 30) + 12] = 230
        T.put(f, t, moment(t) if i % 3 else None, (.1, .2))
    check("a finished piece is ready, the running one is not", T.ready(10) and not T.ready(29.9))
    se = FakeSession(tb)
    N = review.notes(se.log, se.scout, tb, 5, 22) + review.long_ones(se.game.holds, tb, 1, 22)
    p = archive.write(os.path.join(HOME, "games"), T, se, 5, 22, "clip", None, dict(red="Å & B", blue="C/D"), "test", "try it", N)
    # practice: the button is pressed at 1 s, the match runs from 7 to 20 s
    pr = Engine(Settings())
    pr.st["games"] = os.path.join(HOME, "practice")
    pr.se, pr.table, pr.tape, pr.state, pr.name = se, tb, T, "running", "test"
    pr.early, pr.events, pr.waiting, pr.busy, pr.kept = [], [], [], [], {}
    se.last, se.phase, se.matches = dict(t=1.0), dict(kind="practice", match=None, game=None), []
    pr.practice("match")
    waits = pr.task["state"] == "waiting"
    M = dict(no=1, t0=7.0, t1=20.0, games=[dict(no=1, t0=7.0, t1=20.0, score=dict(red=2, blue=5), winner="blue", done=True, from_start=True)], done=True, from_start=True, won=dict(red=0, blue=1))
    se.matches, se.last = [M], dict(t=12.0)
    pr._happened(dict(events=[dict(kind="match started", t=7.0, number=1)]), 12.0)
    runs = pr.task["state"] == "running"
    se.last = dict(t=29.0)
    pr._happened(dict(events=[dict(kind="match over", t=20.0, number=1)]), 29.0)
    pr._look_after_tape(29.0, True)
    G = archive.listing(pr.st["games"]) if hasattr(archive, "listing") else [archive.about(os.path.join(HOME, "practice", q)) for q in os.listdir(os.path.join(HOME, "practice")) if q.endswith(".foos")]
    check("a practice match waits, runs, and is kept when it is over", waits and runs and pr.task is None and len(G) == 1 and G[0]["kind"] == "practice" and G[0]["complete"] and pr.saved[0]["kind"] == "practice")
    T.forget(20)
    check("old pieces are thrown away", not os.path.exists(T.piece(0)) and os.path.exists(T.piece(6)))
    T.close()
    T.remove()
    r = archive.Replay(p)
    n = r.about["pictures"]
    check("it begins at the piece before and ends after it", abs(r.about["play"][0] - 1) < .1 and 19 < r.end < 21)
    f = r.frame(300)
    x = int(np.argmax(f[H // 2, :, 1]))
    check("picture 300 is picture 300", f is not None and abs(x - W * (300 / FPS + 4) / 30) < 15)
    f = r.frame(30)
    check("and one can jump back", abs(int(np.argmax(f[H // 2, :, 1])) - W * (30 / FPS + 4) / 30) < 15)
    a, b = r.moment(7.0), moment(11.0)
    check("the numbers fit the pictures", abs(a["ball"][0] - b["ball"][0]) < .003 and a["score"] == b["score"])
    check("times of events count from the first picture", [e["t"] for e in r.events] == [2.0, 7.0, 9.0, 10.0] and "known" not in r.events[1])
    kinds = {q["kind"] for q in r.notes}
    check("notes for both teams: %s" % ", ".join(sorted(kinds)), kinds >= {"goal", "shot", "pass", "catch", "time"})
    review.summary(r)
    d = os.path.join(HOME, "out")
    r.export(d, ["tables", "video", 5])
    check("taken apart: tables, video, labelled pictures", all(os.path.exists(os.path.join(d, q)) for q in ("track.csv", "events.csv", "video.mp4", "data.yaml")) and len(os.listdir(os.path.join(d, "images"))) == 5)
    c = r.clip(6, 8, os.path.join(HOME, "clip.mp4"), o, .5)
    check("a clip in slow motion", c and os.path.getsize(c) > 2000)
    r.close()
    archive.change(p, notes=[dict(t=1, title="mine")])
    r = archive.Replay(p)
    check("notes can be changed, the video stays", r.notes[0]["title"] == "mine" and len(r.vt) == n and r.frame(200) is not None)
    r.close()
    print("the window")
    st = Settings()
    st["games"] = os.path.join(HOME, "games")
    g = Engine(st)
    cmd, url = serve(g, 8490)

    def ask(path, body=None, **head):
        q = urllib.request.Request(url + path, None if body is None else json.dumps(body).encode(), head)
        try:
            with urllib.request.urlopen(q, timeout=20) as a:
                return a.status, a.read()
        except urllib.error.HTTPError as x:
            return x.code, x.read()
    me = {"X-FoosEye": "1"}
    check("the page and its parts are there", all(ask(q)[0] == 200 for q in ("", "app.js", "app.css", "feed.js", "load.css", "live", "icon.svg", "fonts/Poppins-Bold.ttf", "api/status", "api/about", "api/numbers", "api/people")))
    check("other web pages cannot give commands", ask("api/do/close", {})[0] == 403 and ask("api/status", Host="evil.example")[0] == 403)
    check("only files of the page are given out", ask("../engine.py")[0] == 404 and ask("..%2f..%2fsession.py")[0] == 404 and ask("server.py")[0] == 404)
    check("a wrong file name is refused", ask("api/do/delete", {"file": "../../x.foos"}, **me)[0] == 400)
    G = json.loads(ask("api/games")[1])
    a = json.loads(ask("api/do/review", {"file": G[0]["file"]}, **me)[1])["answer"]
    check("a saved game opens", len(G) == 1 and a["end"] > 19 and len(a["rods"]) == 8)
    with urllib.request.urlopen(url + "feed/review", timeout=10) as q:
        ask("api/do/play", dict(t=5, play=True), **me)
        L = 0
        for _ in range(12):
            h = q.read(8)
            i, j = int.from_bytes(h[:4], "big"), int.from_bytes(h[4:], "big")
            js, pic = q.read(i), q.read(j)
            L += pic[:2] == b"\xff\xd8"
    check("and plays", L >= 8 and json.loads(js or b"{}").get("figures") is not None)
    ask("api/do/look", dict(table=True), **me)
    check("switches are remembered", Settings()["look"]["table"] is True)
    ask("api/do/look", dict(view="analytics", score=True, logo=True, table=False), **me)
    ask("api/do/settings", dict(breaks_analytics=True), **me)
    k = Settings()
    check("live and analytics have the same switches, each with its own state", set(k["look"]) == set(k["look_analytics"]) == {q[0] for q in overlay.LAYERS} and k["look_analytics"]["score"] and not k["look_analytics"]["table"]
          and g.private.overlay.look["score"] and not g.private.overlay.look["table"] and g.overlay.look["table"] and k["breaks_analytics"] and not k["breaks"])
    ask("api/do/score", dict(team="red", by=1), **me)
    check("a corrected score counts in both", g.overlay.more is g.private.overlay.more or not g.threads)
    ask("api/do/preview", dict(view="analytics", on=False), **me)
    check("the preview can be off for one view", Settings()["preview"] == dict(live=True, analytics=False))
    # both pictures with graphics at once, and the numbers alone
    g.table, g.se, g.pos, g.ring, g.trail, g.events, g.early = tb, None, 1.0, [], [], [], []
    for v in g.screens:
        v.overlay.rods = [(q.team, q.name) for q in tb.rods]
    it, got = Item(1.0, np.full((H, W, 3), 90, np.uint8), moment(1.0)), {}
    for v in ("program", "analytics", "numbers"):
        with urllib.request.urlopen(url + "feed/" + v, timeout=10) as q:
            for _ in range(50):
                time.sleep(.02)
                if {"program": g.program, "analytics": g.private.out, "numbers": g.clean}[v].users:
                    break
            g.clean.put((packet(tb, it.m, W, H), b"x")) if v == "numbers" else g._draw(g.public if v == "program" else g.private, it)
            i, j = (int.from_bytes(q.read(4), "big") for _ in range(2))
            got[v] = json.loads(q.read(i)), q.read(j)
    check("both pictures go to the window, and the numbers without a picture", all(got[v][1][:2] == b"\xff\xd8" for v in ("program", "analytics")) and got["analytics"][0]["figures"] and got["numbers"][0]["figures"] and got["numbers"][1] == b"")
    check("the pop-out is there, and analytics is never given to other computers", ask("pop?v=analytics")[0] == 200 and ask("picture.js")[0] == 200 and not any("analytics" in p or "pop" in p or "numbers" in p for p in OPEN))
    ask("api/do/delete", {"file": G[0]["file"]}, **me)
    check("a game can be deleted", json.loads(ask("api/games")[1]) == [])
    g.state, g.pos = "opening", None
    g.load("Loading the video", .34, "1.5 GB of 4.4 GB")
    k = g.status()
    g.swap = "next.mp4"
    n = g.status()
    g.swap = None
    check("loading says what is being done and how far it is", k["loading"] == dict(text="Loading the video", part=.34, more="1.5 GB of 4.4 GB") and k["note"] == "Loading the video 34%, 1.5 GB of 4.4 GB" and n["state"] == "opening" and n["source"] == "next.mp4" and "last video" in n["loading"]["text"])
    ask("api/do/open", dict(source="nothing.mp4"), **me)
    time.sleep(1.5)
    check("a missing file is said clearly", g.state == "error" and "no file" in g.note)
    g.close()
    finish()


def finish():
    import shutil
    speed.stop()
    shutil.rmtree(HOME, ignore_errors=True)
    print("%d wrong" % len(bad))


if __name__ == "__main__":
    main()
    sys.exit(len(bad) > 0)
