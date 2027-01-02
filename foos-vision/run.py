"""Foosball tracker.

  python run.py                          live from the first camera
  python run.py 1                        live from the second camera
  python run.py rtsp://192.168.1.20/live live from a network camera, phone app or stream
  python run.py match.mp4                a video file
  python run.py match.mp4 --start 600 --seconds 120 --save out.mp4
  python run.py --list                   which cameras are there?

Any camera will do. It finds the table by itself, from behind a goal, from above, from the side or from a corner.
Keys in the window: q = quit, p = pause, c = find the table again, r = report so far,
g = another goalie has taken over (starts a new sheet), s = another shooter has taken over. Both mean the goal
where the ball is with a 3-rod, or was last.
"""
import argparse, csv, json, os, threading, time
from collections import deque
import cv2
from foos.session import Session
from foos.source import Live, VideoFile, SourceError, cameras, is_live
from foos.table import CalibrationError
from foos.draw import screen, goal_map
from foos import fiverod, goalie, shooter
from foos.fivewords import sheet_blocker, sheet_passer, tell_blocker, tell_passer
from foos.scout import tell, sheet as goalie_sheet
from foos.report import hit_name, summary, match_report, match_sheet, spans, inside, table


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("source", nargs="?", default="0", help="camera number, address of a stream, or a video file")
    a.add_argument("--list", action="store_true", help="show the cameras of this computer")
    a.add_argument("--size", help="picture size to ask the camera for, e.g. 1280x720 (default: 1920x1080, or what it can do)")
    a.add_argument("--fps", type=int, help="pictures per second to ask the camera for (default: as many as it can)")
    a.add_argument("--exposure", type=float, help="fixed exposure, if the camera allows it; shorter = sharper ball. On Windows e.g. -7 (1/128 s)")
    a.add_argument("--focus", type=float, help="fixed focus, if the camera allows it")
    a.add_argument("--start", type=float, default=0, help="seconds into the video")
    a.add_argument("--seconds", type=float, default=0, help="how long to run (0 = all)")
    a.add_argument("--save", help="write a video with the overlay")
    a.add_argument("--out", default="results", help="folder for events and statistics")
    a.add_argument("--no-window", action="store_true")
    o = a.parse_args()
    if o.list:
        for i, w, h, f in cameras():
            print("camera %d: %d x %d, %.0f pictures per second" % (i, w, h, f))
        return

    live = is_live(o.source)
    se = Session(live=live)
    try:
        if live:
            src = Live(o.source, tuple(int(v) for v in o.size.split("x")) if o.size else None, o.fps, o.exposure, o.focus)
            frames = []
        else:
            src = VideoFile(o.source, o.start, o.seconds)
            frames = src.look_around()
    except SourceError as x:
        raise SystemExit(str(x))
    print("Looking for the table ...")
    while True:
        try:
            while live and len(frames) < 36:                 # about 9 seconds
                frames.append(src.read()[-1][1])
                time.sleep(.25)
            err = se.setup(frames)
            break
        except CalibrationError as x:
            if not live:
                raise SystemExit("Table not found: %s" % x)
            print("Table not found yet:", x)
            frames = frames[12:]
    c = se.tr.cam
    print("Table found (%.1f px%s). Camera %.1f m above the table. Far goalkeeper: %s, near goalkeeper: %s" % (
        err, ", picture turned by %d degrees" % se.turn if se.turn else "", c.centre[2], se.tr.team["L"], se.tr.team["R"]))

    os.makedirs(o.out, exist_ok=True)
    base = os.path.join(o.out, time.strftime("live_%Y-%m-%d_%H%M") if live else os.path.splitext(os.path.basename(o.source))[0])
    writer, recent, checking, moved, sheet, until = None, deque(maxlen=36), [False], [0], None, 0

    def check(f):
        m = se.moved(f)
        moved[0] = moved[0] + 1 if m else 0 if m is False else moved[0]
        checking[0] = False

    n, t0, t_keep, t_check, t, tn = 0, time.time(), -9, 0, 0, 0
    while True:
        try:
            r = src.read()
        except SourceError as x:
            print(x)
            break
        if r is None:
            break
        if live:                                             # the newest picture is worked on, the others are kept for shots
            for q in r[:-1]:
                se.extra(q[1], q[0])
            r = r[-1]
        t, f = r
        s = se.step(f, t)
        f = s["frame"]                                       # upright, and moved back if the table was pushed
        n += 1
        if t - t_keep > .5:
            recent.append(f)
            t_keep = t
        if t - t_check > 10 and not checking[0]:             # camera bumped? look now and then
            t_check, checking[0] = t, True
            threading.Thread(target=check, args=(f.copy(),), daemon=True).start()
        if (moved[0] >= 2 or se.follow.lost) and len(recent) >= 12:
            print("%s  the camera or table moved, finding it again" % clock(t))
            se.find_again(list(recent)[-12:])
            moved[0] = 0
        for e in s["events"]:
            if e["kind"] not in ("counter found", "ball waiting"):
                print("%8s  %s" % (clock(e["t"]), describe(e)))
            if e["kind"] == "match over":
                m = next((m for m in se.matches if m["no"] == e["number"]), None)
                if m:
                    print("\n" + save_match(se, m, base) + "\n")
                    sheet, until = match_sheet(se, m), time.time() + 60
        if o.save or not o.no_window:
            v = screen(f, se.tr, s)
            if o.save:
                if writer is None:
                    writer = cv2.VideoWriter(o.save, cv2.VideoWriter_fourcc(*"mp4v"), 30 if live else src.fps, v.shape[1::-1])
                if live:                                     # keep the real speed, whatever the camera delivers
                    while tn <= t * 30:
                        writer.write(v)
                        tn = max(tn + 1, int(t * 30) - 30)
                else:
                    writer.write(v)
            if not o.no_window:
                cv2.imshow("Foosball", v)
                if sheet is not None:                        # after a match: the numbers of every rod, for a minute
                    cv2.imshow("Rods", sheet)
                    if time.time() > until:
                        cv2.destroyWindow("Rods")
                        sheet = None
                k = cv2.waitKey(1) & 255
                if k == ord("p"):
                    k = cv2.waitKey(0) & 255
                if k == ord("c"):
                    se.find_again(list(recent))
                if k == ord("r") and se.matches:
                    sheet, until = match_sheet(se, se.matches[-1]), time.time() + 60
                if k == ord("g") and se.scout:
                    se.scout.new(se.scout.last)
                if k == ord("s") and se.scout:
                    se.scout.new_shooter(se.scout.last)
                if k == ord("q"):
                    break
        if live and o.seconds and t > o.seconds:
            break
    if live:
        src.close()
    for e in se.finish():
        print("%8s  %s" % (clock(e["t"]), describe(e)))
    if writer:
        writer.release()
    print("\n" + save_all(se, t, base) + "\n%d pictures, %.0f per second. Saved to %s_*" % (n, n / (time.time() - t0), base))


def clock(t):
    return "%d:%02d:%04.1f" % (t // 3600, t % 3600 // 60, t % 60) if t >= 3600 else "%d:%04.1f" % (t // 60, t % 60)


def save_match(se, m, base):
    """Report, picture of the rods and goal map for one match. -> the report"""
    text, _ = match_report(se, m)
    name = "%s_match%d" % (base, m["no"])
    with open(name + ".txt", "w", encoding="utf-8") as fh:
        fh.write(text)
    cv2.imwrite(name + "_rods.png", match_sheet(se, m))
    G = [e for e in se.log if e["kind"] == "GOAL" and inside(e["t"], spans(m))]
    if G:
        cv2.imwrite(name + "_goals.png", goal_map(G, se.tr, "Match %d" % m["no"]))
    return text


def save_all(se, t, base):
    log = sorted(se.log, key=lambda e: e["t"])
    with open(base + "_events.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["seconds", "part", "event", "details"])
        for e in log:
            m = next((m for m in se.matches if inside(e["t"], spans(m))), None)
            w.writerow([e["t"], "match %d" % m["no"] if m else "", e["kind"],
                        json.dumps({k: v for k, v in e.items() if k not in ("t", "kind", "path", "roll", "side", "tried") and v is not None}, default=float)])
    with open(base + "_events.json", "w", encoding="utf-8") as fh:         # everything, with the way of the ball in metres
        json.dump(log, fh, default=float)
    for m in se.matches:
        save_match(se, m, base)
    if not se.matches and se.goals:
        cv2.imwrite(base + "_goals.png", goal_map([e for e in log if e["kind"] == "GOAL"], se.tr, os.path.basename(base)))
    save_players(se.scout, log, base)
    text, data = summary(se, t)
    with open(base + "_rods.csv", "w", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows(table(data))
    with open(base + "_summary.json", "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1, default=float)
    with open(base + "_summary.txt", "w", encoding="utf-8") as fh:
        fh.write(text)
    return text


def save_players(scout, log, base):
    """Both sides of every shot from the 3-rods and of every pass from the 5-rods: a report for each player, and everything as tables"""
    men, G = scout.shooters(log), scout.all()                # the shooters first: they tell where every goalie was shot at
    A = [dict(kind="goalie", tell=tell, sheet=goalie_sheet, h=g.habits(), least=5) for g in G]
    A += [dict(kind="shooter", tell=shooter.tell, sheet=shooter.sheet, h=m.habits(), least=5) for m in men]
    B, P = scout.fives(log)
    A += [dict(kind="5-rod_defence", tell=tell_blocker, sheet=sheet_blocker, h=b.habits(), least=5) for b in B]
    A += [dict(kind="5-rod_offence", tell=tell_passer, sheet=sheet_passer, h=p.habits(), least=5) for p in P]
    for a in A:
        h = a["h"]
        if h.get("possessions", h.get("holds")) >= a["least"]:
            name = "%s_%s_%s" % (base, a["kind"], h["name"].replace(" ", "_"))
            with open(name + ".txt", "w", encoding="utf-8") as fh:
                fh.write(a["tell"](h))
            with open(name + ".json", "w", encoding="utf-8") as fh:
                json.dump(h, fh, indent=1, default=float)
            cv2.imwrite(name + ".png", a["sheet"](h))
    for name, L in (("shots", men), ("passes", P)):
        R = [r for m in L for r in m.rows()]
        if R:
            with open("%s_%s.csv" % (base, name), "w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, list(R[0]))
                w.writeheader()
                w.writerows(sorted(R, key=lambda r: r["seconds"]))
    who = {id(p): m.name for m in men for p in m.p}
    if G:
        goalie.save(base + "_possessions.npz", sorted(((p, g.name, who.get(id(p))) for g in G for p in g.p), key=lambda r: r[0].t0))
    if B:
        who = {id(p): m.name for m in P for p in m.p}
        fiverod.save(base + "_holds.npz", sorted(((p, b.name, who.get(id(p))) for b in B for p in b.p), key=lambda r: r[0].t0))


def describe(e):
    e = dict(e, hit=hit_name(e, False) or None)
    return e["kind"] + "  " + "  ".join("%s=%s" % (k, v) for k, v in e.items() 
                                       if k not in ("t", "kind", "source", "path", "aim_x", "turned", "hit_sure", "grip_sure", "entry_seen", "side", "roll", "hit_at", "marked", "tried", "setup", "goals_by") and v is not None)


if __name__ == "__main__":
    main()
